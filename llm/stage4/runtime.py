"""Owner-side T4 training, checkpoint recovery, and paired evaluation."""
import gc
import hashlib
import json
import os
import random
import shutil
import time
import uuid
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from dataset import SPLITS, check, encode, peer_holds, score, sha, verified_rows

BASE = "Qwen/Qwen2.5-1.5B-Instruct"
REV = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
SEED = 4204
CONFIG = dict(max_length=512, rank=16, alpha=32, dropout=0.05, lr=1e-4,
              micro_batch=1, accumulation=16, epochs=3, patience=2, save_every=5,
              modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"])
ADAPTERS = {
    "V1": ("qlora_synthetic_pilot_v1","765eba5d78a405f7c9435cf135bb14b1a0c5c3f3146cea338de890218e6f36d7"),
    "V2": ("qlora_tool_strategy_v2","c9734a314a0692d3e7e0d6eae25474910533cb42684c79d8ce9423a1c92bf776"),
    "V3": ("qlora_tool_strategy_v3_schema","cea91ba74672ad3e8813bf75e2a0094d031025f7f1ac5c27f99a5e3fb92f9bbf"),
}
GENERATION = {"max_new_tokens": 192, "do_sample": False, "use_cache": True}


def atomic(path, value):
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True)+"\n", encoding="utf-8")
    os.replace(tmp, path)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def file_map(directory):
    return {p.relative_to(directory).as_posix():sha(p) for p in directory.rglob("*")
            if p.is_file() and p.name != "receipt.json"}


def save_checkpoint(folder, step, signature, model, state):
    import torch
    temp = folder/f".pending-{uuid.uuid4().hex}"
    temp.mkdir()
    model.save_pretrained(temp/"adapter", safe_serialization=True)
    torch.save(state, temp/"state.pt")
    atomic(temp/"receipt.json", {"signature":signature,"step":step,"files":file_map(temp)})
    target = folder/f"step-{step:06d}-{uuid.uuid4().hex[:8]}"
    os.replace(temp, target)
    return target


def verified_checkpoints(folder, signature):
    verified = []
    for path in folder.glob("step-*"):
        try:
            receipt = json.loads((path/"receipt.json").read_text())
            required = {"state.pt","adapter/adapter_model.safetensors","adapter/adapter_config.json"}
            if (receipt["signature"] == signature and required <= receipt["files"].keys()
                    and receipt["files"] == file_map(path)):
                verified.append((receipt["step"],path.stat().st_mtime_ns,path))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return [item[2] for item in sorted(verified, reverse=True)]


def cuda_info():
    import bitsandbytes as bnb
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Select a free T4 GPU runtime before Run all.")
    props = torch.cuda.get_device_properties(0)
    x = torch.randn((128,128), device="cuda", dtype=torch.float16)
    q, state = bnb.functional.quantize_4bit(x, quant_type="nf4", compress_statistics=True)
    y = bnb.functional.dequantize_4bit(q, state)
    if not torch.isfinite(y).all().item() or y.shape != x.shape:
        raise RuntimeError("NF4 compatibility check failed")
    return {"gpu":props.name,"vram_gib":round(props.total_memory/2**30,2),"cuda":torch.version.cuda,
            "nf4_roundtrip":True,"packages":{p:version(p) for p in
                ("torch","bitsandbytes","peft","transformers","accelerate","sentence-transformers")}}


def freeze(source, receipt, out, tokenizer, cache):
    from sentence_transformers import SentenceTransformer
    from quality import context_prompt

    rows = verified_rows(source, receipt)
    sentence_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2",
        revision="c9745ed1d9f207416be6d2e6f8de32d1f16199bf", cache_folder=str(cache), device="cpu")
    vectors = sentence_model.encode([context_prompt(row) for row in rows], normalize_embeddings=True,
                                    show_progress_bar=True)
    near = peer_holds(rows, vectors)
    eligible = {s:[] for s in SPLITS}
    excluded = {}
    for row in rows:
        try:
            if row["id"] in near:
                raise ValueError("cross_split_semantic_similarity")
            check(row)
            encoded = encode(row, tokenizer, CONFIG["max_length"])
            eligible[row["split"]].append(dict(row, encoded=encoded))
        except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
            # Keep IDs private. Pydantic and JSON exceptions may contain input values.
            reason = str(exc) if type(exc) is ValueError and "\n" not in str(exc) and len(str(exc)) < 100 else type(exc).__name__
            excluded[row["id"]] = reason
    if any(not eligible[s] for s in SPLITS):
        raise RuntimeError("An eligible split is empty after safety checks")
    atomic(out/"private_exclusions.json",excluded)
    for split, items in eligible.items():
        atomic(out/f"private_{split}.json",items)
    report = {"source_rows":len(rows), "eligible":{k:len(v) for k,v in eligible.items()},
              "sha256":{k:sha(out/f"private_{k}.json") for k in eligible},
              "exclusion_counts":dict(Counter(excluded.values())),
              "semantic_cross_split_holds":len(near), "semantic_threshold":0.90,
              "max_tokens":max(len(r["encoded"]["input_ids"]) for v in eligible.values() for r in v),
              "distributions":{k:{field:dict(Counter(r[field] for r in rows)) for field in
                ("kind","category","language","industry","region")} for k,rows in eligible.items()},
              "review_scope":"Deterministic contracts and conservative heuristics. Subjective and factual quality are not independently certified.",
              "production_approved":0}
    atomic(out/"dataset.json",report)
    return eligible, report


def load_base(cache, quantized):
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    quant = BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16) if quantized else None
    return AutoModelForCausalLM.from_pretrained(BASE,revision=REV,cache_dir=cache,
        torch_dtype=torch.float16,device_map={"":0},quantization_config=quant,trust_remote_code=False)


def loss_for(model, row):
    import torch
    batch = {k:torch.tensor([v],device="cuda") for k,v in row["encoded"].items()}
    return model(**batch, use_cache=False).loss


def train(out, data, signature, cache):
    import math
    import torch
    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
    from transformers import get_cosine_schedule_with_warmup, set_seed

    ck = out/"checkpoints"
    ck.mkdir(exist_ok=True)
    done = out/"training.json"
    if done.exists():
        report = json.loads(done.read_text())
        if report["signature"] == signature and file_map(out/"best_adapter") == report["adapter_files"]:
            return report
        raise RuntimeError("Completion marker or adapter does not match the current run.")
    set_seed(SEED)
    candidates = verified_checkpoints(ck,signature)
    latest = candidates[0] if candidates else None
    model = prepare_model_for_kbit_training(load_base(cache,True),use_gradient_checkpointing=True,
                                             gradient_checkpointing_kwargs={"use_reentrant":False})
    model = PeftModel.from_pretrained(model, latest/"adapter", is_trainable=True) if latest else get_peft_model(
        model,LoraConfig(r=CONFIG["rank"],lora_alpha=CONFIG["alpha"],lora_dropout=CONFIG["dropout"],
                         target_modules=CONFIG["modules"],task_type="CAUSAL_LM"))
    trainable = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=CONFIG["lr"])
    updates = math.ceil(len(data["train"])/CONFIG["accumulation"])
    total = updates*CONFIG["epochs"]
    scheduler = get_cosine_schedule_with_warmup(optimizer, max(1,round(total*.05)), total)
    scaler = torch.amp.GradScaler("cuda")
    progress = dict(step=0,epoch=0,next_batch=0,best=None,stale=0,history=[],train_losses=[],
                    resume_events=[],elapsed_seconds=0.)
    torch.cuda.reset_peak_memory_stats()
    sample = max(data["train"], key=lambda r:len(r["encoded"]["input_ids"]))
    start = time.monotonic()
    model.train()
    with torch.autocast("cuda",dtype=torch.float16):
        probe = loss_for(model,sample)
    if not torch.isfinite(probe):
        raise RuntimeError("NF4 forward pass produced nonfinite loss")
    probe.backward()
    if not any(p.grad is not None and torch.isfinite(p.grad).all().item() and torch.count_nonzero(p.grad).item() for p in trainable):
        raise RuntimeError("NF4 backward pass did not produce usable adapter gradients")
    optimizer.zero_grad(set_to_none=True)
    hardware = {"forward_backward_seconds":round(time.monotonic()-start,3),
                "peak_allocated_gib":round(torch.cuda.max_memory_allocated()/2**30,3),
                "peak_reserved_gib":round(torch.cuda.max_memory_reserved()/2**30,3)}
    if latest:
        state = torch.load(latest/"state.pt", weights_only=True,map_location="cpu")
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        torch.set_rng_state(state["torch_rng"])
        torch.cuda.set_rng_state_all(state["cuda_rng"])
        random.setstate(state["python_rng"])
        progress = state["progress"]
        progress["resume_events"].append(progress["step"])
        print(f"Resumed from update {progress['step']}",flush=True)
    else:
        set_seed(SEED)

    tick = time.monotonic()
    elapsed_before = progress["elapsed_seconds"]
    starting_step = progress["step"]

    def publish():
        progress["elapsed_seconds"] = elapsed_before + time.monotonic()-tick
        state = dict(progress=progress,optimizer=optimizer.state_dict(),scheduler=scheduler.state_dict(),
                     scaler=scaler.state_dict(),torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state_all(),
                     python_rng=random.getstate())
        path = save_checkpoint(ck,progress["step"],signature,model,state)
        verified = verified_checkpoints(ck,signature)
        keep = {p.name for p in verified[:2]}
        if progress["best"]:
            keep.add(progress["best"]["checkpoint"])
        for old in ck.glob("step-*"):
            if old.name not in keep and ((old/"best_only.json").exists() or old in verified):
                shutil.rmtree(old)
        return path

    while progress["epoch"] < CONFIG["epochs"] and progress["stale"] < CONFIG["patience"]:
        epoch = progress["epoch"]
        indices = list(range(len(data["train"])))
        random.Random(SEED+epoch).shuffle(indices)
        model.train()
        accumulation = CONFIG["accumulation"]
        for offset in range(progress["next_batch"],len(indices),accumulation):
            batch = indices[offset:offset+accumulation]
            loss_values = []
            for index in batch:
                with torch.autocast("cuda",dtype=torch.float16):
                    loss = loss_for(model,data["train"][index])
                if not torch.isfinite(loss):
                    raise RuntimeError("Nonfinite training loss")
                loss_values.append(loss.item())
                scaler.scale(loss/len(batch)).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(trainable,1.)
            scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            if scaler.get_scale() >= scale:
                scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            progress["step"] += 1
            progress["next_batch"] = offset+len(batch)
            mean = sum(loss_values)/len(loss_values)
            progress["train_losses"].append(mean)
            elapsed = time.monotonic()-tick
            eta = elapsed/max(1,progress["step"]-starting_step)*(total-progress["step"])
            print(f"Update {progress['step']}/{total} loss={mean:.4f} elapsed={elapsed:.0f}s eta={eta:.0f}s",flush=True)
            if progress["step"] % CONFIG["save_every"] == 0:
                publish()
        model.eval()
        with torch.no_grad(), torch.autocast("cuda",dtype=torch.float16):
            val = sum(loss_for(model,r).item() for r in data["validation"])/len(data["validation"])
        if not math.isfinite(val):
            raise RuntimeError("Nonfinite validation loss")
        print(f"Epoch {epoch+1} validation loss {val:.4f}",flush=True)
        progress["history"].append({"epoch":epoch+1,"validation_loss":val})
        progress["epoch"] += 1
        progress["next_batch"] = 0
        improved = progress["best"] is None or val < progress["best"]["loss"]-1e-4
        progress["stale"] = 0 if improved else progress["stale"]+1
        if improved:
            # Save the new best first, then publish state that references its immutable directory.
            best = save_checkpoint(ck,progress["step"],signature,model,{"progress":progress})
            atomic(best/"best_only.json",{"validation_loss":val})
            progress["best"] = {"loss":val,"checkpoint":best.name}
        publish()

    best_folder = ck/progress["best"]["checkpoint"]
    best_receipt = json.loads((best_folder/"receipt.json").read_text())
    best_files = file_map(best_folder)
    best_files.pop("best_only.json", None)
    if best_receipt["signature"] != signature or best_files != best_receipt["files"]:
        raise RuntimeError("Best checkpoint failed integrity verification")
    best = best_folder/"adapter"
    temp = out/f".best-{uuid.uuid4().hex}"
    shutil.copytree(best,temp)
    if (out/"best_adapter").exists():
        shutil.rmtree(out/"best_adapter")
    os.replace(temp,out/"best_adapter")
    hardware["training_peak_reserved_gib"] = round(torch.cuda.max_memory_reserved()/2**30,3)
    report = dict(progress, signature=signature, hardware=hardware, adapter_files=file_map(out/"best_adapter"))
    atomic(done,report)
    return report


def evaluate(root, out, test, tokenizer, cache):
    import statistics
    import torch
    from peft import PeftModel

    models = {"Base_Qwen":None}
    skipped = {}
    for name,(directory,digest) in ADAPTERS.items():
        path = root/"models"/directory/"adapter"
        config_file = path/"adapter_config.json"
        weights = path/"adapter_model.safetensors"
        if not config_file.is_file() or not weights.is_file():
            skipped[name] = {"status":"adapter_unavailable"}
        elif sha(weights) != digest or json.loads(config_file.read_text()).get("base_model_name_or_path") != BASE:
            skipped[name] = {"status":"adapter_identity_mismatch"}
        else:
            models[name] = path
    models["V4"] = out/"best_adapter"
    summaries = {}
    for name,path in models.items():
        identity = fingerprint({"model":BASE,"revision":REV,"generation":GENERATION,
                                "test":sha(out/"private_test.json"),"adapter":file_map(path) if path else None,
                                "precision":"FP16","torch":torch.__version__})
        progress = out/f"private_eval_{name}_{identity}.json"
        predictions = json.loads(progress.read_text()) if progress.exists() else {}
        peak = max((p["peak_allocated_gib"] for p in predictions.values()),default=0)
        if any(r["id"] not in predictions for r in test):
            model = load_base(cache,False)
            if path:
                model = PeftModel.from_pretrained(model,path)
            model.eval()
            torch.cuda.reset_peak_memory_stats()
            for row in test:
                if row["id"] in predictions:
                    continue
                ids = tokenizer.apply_chat_template(row["messages"][:-1],tokenize=True,
                    add_generation_prompt=True,return_dict=False,return_tensors="pt").to("cuda")
                torch.cuda.synchronize()
                start = time.monotonic()
                with torch.inference_mode():
                    output = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                        pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,**GENERATION)
                torch.cuda.synchronize()
                elapsed = time.monotonic()-start
                answer = tokenizer.decode(output[0,ids.shape[1]:],skip_special_tokens=True).strip()
                peak = max(peak,round(torch.cuda.max_memory_allocated()/2**30,3))
                predictions[row["id"]] = dict(score(row,answer),response=answer,seconds=elapsed,
                    peak_allocated_gib=peak)
                atomic(progress,predictions)
                if len(predictions)%10 == 0:
                    print(f"{name} evaluation {len(predictions)}/{len(test)}",flush=True)
            del model
            gc.collect()
            torch.cuda.empty_cache()

        def summarize(subset):
            records = [predictions[r["id"]] for r in subset]
            values = [p["objective"] for p in records if p["objective"] is not None]
            return {"rows":len(records),"objective_correct":sum(values),"objective_total":len(values),
                    "structured_valid":sum(p.get("structured_valid",False) for p in records),
                    "critical_signal_count":sum(p.get("critical_signal",False) for p in records),
                    "unsupported_claim_signal_count":sum(p.get("claim_signal",False) for p in records),
                    "subjective_pending":len(records)-len(values)}
        summaries[name] = dict(summarize(test),status="evaluated",peak_allocated_gib=peak,
                               median_generation_seconds=statistics.median(p["seconds"] for p in predictions.values()))
        for field in ("category","kind","language"):
            summaries[name][field] = {value:summarize([r for r in test if r[field]==value])
                                      for value in sorted({r[field] for r in test})}
        atomic(out/f"private_subjective_review_{name}.json",[
            {"id":r["id"],"messages":r["messages"],"prediction":predictions[r["id"]]["response"],
             "rubric":{"context_and_relevance":"0–2","actionability":"0–2",
                       "evidence_and_assumptions":"0–2","handling_uncertainty":"0–2"}}
            for r in test if predictions[r["id"]]["objective"] is None])
    v4 = summaries["V4"]
    comparisons = {name:{"objective_correct_delta":v4["objective_correct"]-report["objective_correct"],
                         "critical_signal_delta":v4["critical_signal_count"]-report["critical_signal_count"]}
                   for name, report in summaries.items() if name!="V4"}
    return dict(models=dict(summaries,**skipped),v4_deltas=comparisons,
                generation=GENERATION,precision="FP16",subjective_review="pending",
                signal_limitations="Automated claim and critical signals are heuristics, not verified hallucination or safeguard rates.",
                recommendation="Review paired results and subjective packets before choosing a deployment model.")


def run(root, receipt, code_hash):
    from transformers import AutoTokenizer
    hardware = cuda_info()
    cache = root/"Stage4_V4_Experimental"/"hf_cache"
    cache.mkdir(parents=True,exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(BASE,revision=REV,cache_dir=cache,trust_remote_code=False)
    configuration = {"code":code_hash,"base":BASE,"revision":REV,"seed":SEED,
                     "settings":CONFIG,"receipt":receipt,"packages":hardware["packages"],
                     "gpu":hardware["gpu"],"cuda":hardware["cuda"]}
    run_key = fingerprint(configuration)
    out = cache.parent/run_key
    out.mkdir(exist_ok=True)
    print("Stage 4 run ID:", run_key, flush=True)
    source = root/"Stage3F_Final_Dataset_Readiness_v1"
    verified_rows(source,receipt)
    dataset_receipt = out/"dataset.json"
    if dataset_receipt.exists():
        dataset = json.loads(dataset_receipt.read_text())
        if any(sha(out/f"private_{k}.json")!=dataset["sha256"][k] for k in SPLITS):
            raise RuntimeError("Frozen dataset checksum mismatch")
        data = {k:json.loads((out/f"private_{k}.json").read_text()) for k in SPLITS}
    else:
        data,dataset = freeze(source,receipt,out,tokenizer,cache)
    signature = fingerprint([configuration,dataset["sha256"]])
    training = train(out,data,signature,cache)
    evaluation = evaluate(root,out,data["test"],tokenizer,cache)
    public_config = {k:v for k,v in configuration.items() if k!="receipt"}
    report = dict(experimental=True,configuration=public_config,dataset=dataset,hardware=hardware,
                  training=training,evaluation=evaluation,
                  production_blockers=["independent acceptance","protected evaluation authorization"],
                  protected_evaluation_accessed=False)
    atomic(out/"stage4_report.json",report)
    archive = out/"BizPilot_Stage4_V4_Results.zip"
    tmp = out/f".results-{uuid.uuid4().hex}.zip"
    with ZipFile(tmp,"w",ZIP_DEFLATED) as zip_file:
        zip_file.write(out/"stage4_report.json","stage4_report.json")
    os.replace(tmp,archive)
    return archive
