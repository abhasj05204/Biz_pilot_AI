"""Conditional planning only: no CUDA model initialization or training."""
def proposal(candidate_tokens,approved_rows=0,approved_tokens=None,hardware=None):
    """Never select a final config from provisional candidate counts."""
    blockers=[]
    if approved_rows<=0 or not approved_tokens:blockers.append("approved_training_corpus_and_actual_token_lengths_missing")
    if not hardware or not hardware.get("nf4_forward_backward_pass"):blockers.append("actual_gpu_nf4_training_preflight_missing")
    blockers.extend(["independent_acceptance_and_protected_release_authorization_required"])
    return {
      "status":"blocked_no_training",
      "model":"Qwen/Qwen2.5-1.5B-Instruct","revision":"989aa7980e4cf806f80c7fef2b1adb7bc71aa306",
      "approved_rows":approved_rows,"candidate_token_observation":candidate_tokens,"final_config":None,
      "experimental_starting_point":{"quantization":"NF4 double quantization; fp16 compute on T4","lora_rank":16,"lora_alpha":32,"lora_dropout":0.05,"target_modules":["q_proj","k_proj","v_proj","o_proj"],"initial_lr":0.0001,"lr_sweep":[0.00005,0.0001,0.0002],"micro_batch_start":1,"gradient_accumulation":16,"max_epochs_to_compare":3,"warmup_ratio":0.05,"scheduler":"cosine","early_stopping":"patience 2 validation evaluations; require critical safeguards; select by held validation not train loss","gradient_checkpointing":True,"packing":False,"loss":"final assistant only, pad and prefix -100","save_total_limit":3,"optimizer":"paged_adamw_8bit after native NF4 preflight; test torch AdamW fallback","save_state":"adapter, optimizer, scheduler, scaler, trainer state, RNG, immutable dataset and config hashes"},
      "context_rule":"choose smallest supported bucket covering approved max without target truncation; handle long rows explicitly; candidate 512 observation is not final",
      "gpu_preflight":"record torch CUDA runtime, driver, GPU VRAM, bitsandbytes native binary/version, actual NF4 quantize/dequantize plus single forward/backward in disposable pilot; T4 fp16, no bf16 assumption; resolve mismatch using compatible installed wheel/runtime rather than arbitrary binary override",
      "schedule_rule":"updates_per_epoch=ceil(train_rows/(micro_batch*accumulation*world_size)); estimate minutes from measured steady-state step time plus evaluation/checkpoint overhead after GPU preflight",
      "time_estimate":None,"vram_estimate":None,"blockers":blockers
    }
