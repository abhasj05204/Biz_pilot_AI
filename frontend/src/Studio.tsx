import StrategyDecisions, { ProfileFields, emptyProfile } from "./StrategyDecisions";
import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { ThemeToggle, useTheme } from "./Theme";
import BrandedLoader from "./BrandedLoader";
import {usePageTransition,workspaceLoader} from "./PageTransition";
import GlassIcon, {type GlassTone} from "./GlassIcon";
import { ChartNoAxesCombined, Target, Settings2, PanelLeftClose, PanelLeftOpen, Menu } from "lucide-react";
const Overview = lazy(()=>import("./Overview"));
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronRight,
  Compass,
  FileText,
  FolderOpen,
  Globe2,
  LayoutGrid,
  Lightbulb,
  Plus,
  ShoppingBag,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Utensils,
  Workflow,
  X,
} from "lucide-react";
import {
  post,
  apiFetch,
  downloadPlan,
  downloadSaved,
  type PlanRequest,
  type Plan,
  type Scenario,
} from "./api";
import { CashChart, StrategyChart } from "./ComparisonCharts";
import "./studio.css";
import GuardedTools from "./GuardedTools";
const ProjectAdvisor = lazy(()=>import("./ProjectAdvisor"));
const MyProjects = lazy(()=>import("./MyProjects"));

const initial = {
  profile: emptyProfile,
  title: "",
  currency: "INR",
  request: { idea: "", geography: "India", constraints: "" },
  strategy: {
    delivery: "digital",
    recurring_need: true,
    has_inventory: false,
    serves_businesses: false,
    low_capital: true,
  },
  financials: {
    monthly_units: "100",
    unit_price: "100",
    unit_cost: "60",
    monthly_fixed_cost: "2000",
    initial_cash: "10000",
    startup_cost: "5000",
    monthly_growth: "0",
  },
  downside_sales_factor: 0.7,
  upside_sales_factor: 1.3,
  use_ai: false,
  selected_model: null as string | null,
};
type Brief = typeof initial;
type Report = Plan & {
  strategy_inputs: Brief["strategy"];
  financial_inputs: Brief["financials"];
  request: Brief["request"];
  scenarios: Scenario[];
  selected_model: string;
  downside_sales_factor: number;
  upside_sales_factor: number;
};
type RecordRow = {
  title: string;
  id: string;
  geography: string;
  created_at: string;
};
const examples = [
  {
    title: "Meal subscription",
    tag: "Food & beverage",
    icon: Utensils,
    idea: "A weekly tiffin subscription for office workers in Indore who need affordable, fresh lunches delivered on time.",
    delivery: "physical",
    stock: true,
    b2b: false,
  },
  {
    title: "AI workflow assistant",
    tag: "B2B software",
    icon: Workflow,
    idea: "An AI software assistant that helps small agencies automate client reports from spreadsheets and send weekly updates.",
    delivery: "digital",
    stock: false,
    b2b: true,
  },
  {
    title: "Sustainable fashion",
    tag: "E-commerce",
    icon: ShoppingBag,
    idea: "An online clothing store selling made-to-order everyday essentials to shoppers looking for low-waste alternatives.",
    delivery: "hybrid",
    stock: true,
    b2b: false,
  },
];
const costs = {
  initial_cash: "Starting capital",
  startup_cost: "Startup cost",
  monthly_units: "First month units",
  unit_price: "Price per unit",
  unit_cost: "Cost per unit",
  monthly_fixed_cost: "Monthly fixed costs",
  monthly_growth: "Monthly growth (fraction)",
};
const checks = {
  recurring_need: "Recurring need",
  has_inventory: "Own inventory",
  serves_businesses: "Business buyers",
  low_capital: "Limited budget",
};
const trade: Record<string, string> = {
  Subscription:
    "Needs frequent value. Track cancellations and support per renewal.",
  "Direct sales":
    "Requires a reliable sales channel. Returns can erase margin.",
  "Service fee": "Confirm paid scope first. Delivery hours limit capacity.",
  Licensing: "Verify asset rights. Allow time for buyer procurement.",
  Freemium: "Free users consume resources. Measure upgrades before expansion.",
  "Marketplace commission":
    "Recruit both sides locally. Track failed matches and refunds.",
  Wholesale: "Confirm minimum orders. Slow buyer payments can tie up cash.",
};
const tabs = [
  "Decisions",
  "Overview",
  "Models",
  "Audience",
  "Pricing",
  "Go-to-market",
  "Risks",
  "Financials",
  "Sources",
  "Full plan",
];
const err = (e: unknown) =>
  e instanceof Error ? e.message : "Please try again.";
const fmt = (n: string | number) =>
  Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 });
function payload(p: Report): PlanRequest {
  return {
    title: p.title,
    currency: p.currency,
    request: p.request,
    grounded: p.grounded,
    profile: p.profile,
    strategy: p.strategy_inputs,
    financials: p.financial_inputs,
    ...{
      selected_model: p.selected_model,
      downside_sales_factor: p.downside_sales_factor,
      upside_sales_factor: p.upside_sales_factor,
    },
  };
}

const toolEntries:Record<string,string>={"Manual tools":"analysis","Financial intelligence":"advanced","Market intelligence":"market","Business strategy":"decisions","Scenario analysis":"finance","Reports":"plan"};
const routes:Record<string,string>={"Overview":"overview","New analysis":"new-analysis","Project advisor":"advisor","My projects":"projects","Saved plans":"saved-plans","Manual tools":"tools","Guarded tools":"guarded","Guide":"guide","Financial intelligence":"finance","Market intelligence":"market","Business strategy":"strategy","Scenario analysis":"scenarios","Reports":"reports","Settings":"settings"};
const fromLocation=()=>Object.keys(routes).find(k=>routes[k]===new URLSearchParams(location.search).get("view"))||"Overview";
export default function Studio({ manual }: { manual: (entry:string,revision:number)=>ReactNode }) {
  const [page, setPage] = useState(fromLocation),
    [brief, set] = useState(initial),
    [plan, show] = useState<Report | null>(null);
  const [savedSnapshotId, setSavedSnapshotId] = useState<string|null>(null);
  const [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [notice, say] = useState(""),
    [collapsed, collapse] = useState(false), [mobileNav,setMobileNav]=useState(false), [projectStart,setProjectStart]=useState<string|undefined>(()=>fromLocation()==="Project advisor"?new URLSearchParams(location.search).get("project")||undefined:undefined), [manualEntry,setManualEntry]=useState(toolEntries[fromLocation()]||"analysis"),
    [advanced, expand] = useState(false);
  const [entryRevision, setEntryRevision] = useState(0);
  const [tab, select] = useState("Overview"),
    [rows, list] = useState<RecordRow[]>([]),
    [historyLoaded, setHistoryLoaded] = useState(false),
    [query, search] = useState(""),
    [offset, move] = useState(0);
  const {dark,preference,setPreference}=useTheme();
  const transition=usePageTransition();
  useEffect(()=>{const listener=()=>{if(!location.pathname.startsWith("/workspace"))return;const next=fromLocation();if(next!==page)transition(workspaceLoader(next),"Opening "+next.toLowerCase());setPage(next);setProjectStart(next==="Project advisor"?new URLSearchParams(location.search).get("project")||undefined:undefined);if(toolEntries[next]){setManualEntry(toolEntries[next]);setEntryRevision(v=>v+1);}setMobileNav(false);};addEventListener("popstate",listener);return()=>removeEventListener("popstate",listener);},[page,transition]);
  function go(name: string, projectId?:string) {
    if(toolEntries[name]){setManualEntry(toolEntries[name]);setEntryRevision(v=>v+1);}
    if(name!=="Project advisor")setProjectStart(undefined);else if(projectId||name!==page)setProjectStart(projectId);
    if(name!==page)transition(workspaceLoader(name),"Opening "+name.toLowerCase());
    if(routes[name]&&(name!==page||projectId)){const url=new URL(location.href);url.searchParams.set("view",routes[name]);url.searchParams.delete("register");if(name==="Project advisor"&&projectId)url.searchParams.set("project",projectId);else url.searchParams.delete("project");if(url.href!==location.href)history.pushState(null,"",url);}
    setMobileNav(false);setPage(name);
    fail("");
    say("");
    window.scrollTo(0, 0);
  }
  function edit(b: Brief) {
    set(b);
    show(null);
    fail("");
    say("");
  }
  async function run(action: () => Promise<void>) {
    wait(true);
    fail("");
    say("");
    try {
      await action();
    } catch (e) {
      fail(err(e));
    } finally {
      wait(false);
    }
  }
  function load(skip = 0) {
    setHistoryLoaded(false);
    return run(async () => {
      const r = await apiFetch("/api/v1/saved-plans?limit=20&offset=" + skip);
      if (!r.ok) throw Error("History requires a connected database.");
      list(await r.json());
      move(skip);
      setHistoryLoaded(true);
    });
  }
  useEffect(() => {
    if (page === "Saved plans") void load();
    else setHistoryLoaded(false);
  }, [page]);
  function generate(b: Brief) {
    return run(async () => {
      const data = await post<{ plan: Report }>("studio", {
        ...b,
        title: b.title.trim() || b.request.idea.trim().slice(0, 70),
      });
      set({ ...b, title: data.plan.title });
      setSavedSnapshotId(null);
      show(data.plan);
      select("Overview");
      go("Strategy report");
    });
  }
  function revisit(id: string) {
    run(async () => {
      const r = await apiFetch("/api/v1/saved-plans/" + id);
      if (!r.ok) throw Error("Could not open this snapshot.");
      const p: Report = (await r.json()).plan;
      set({
        ...initial,
        title: p.title,
        currency: p.currency,
        request: p.request,
        profile: p.profile ?? emptyProfile,
        downside_sales_factor: p.downside_sales_factor,
        upside_sales_factor: p.upside_sales_factor,
        financials: p.financial_inputs,
        strategy: p.strategy_inputs,
        use_ai: false,
        selected_model: p.selected_model ?? null,
      } as Brief);
      setSavedSnapshotId(id);
      show(p);
      select("Overview");
      go("Strategy report");
    });
  }
  const nav = [
    ["Overview",LayoutGrid,"cobalt"],["Project advisor",Sparkles,"glacier"],["My projects",FolderOpen,"violet"],
    ["Financial intelligence",ChartNoAxesCombined,"mint"],["Market intelligence",Globe2,"cobalt"],["Business strategy",Target,"violet"],
    ["Scenario analysis",SlidersHorizontal,"amber"],["New analysis",Plus,"glacier"],["Saved plans",BookOpen,"cobalt"],["Reports",FileText,"violet"],
    ["Manual tools",Workflow,"mint"],["Guarded tools",Compass,"glacier"],["Settings",Settings2,"cobalt"],["Guide",BookOpen,"glacier"],
  ] as const;
  return (
    <div className={"studio" + (dark ? " night" : "")+(collapsed?" collapsed":"")}>
      <button className="workspace-mobile-toggle" type="button" aria-expanded={mobileNav} aria-label={mobileNav?"Close workspace menu":"Open workspace menu"} onClick={()=>setMobileNav(!mobileNav)}>{mobileNav?<X/>:<Menu/>}</button>
      <aside className={mobileNav?"mobile-open":""}>
        <a className="bp-wordmark studio-brand" href="/">BizPilot<span> AI</span></a>
        <button type="button" className="collapse-sidebar" aria-label={collapsed?"Expand sidebar":"Collapse sidebar"} onClick={()=>collapse(!collapsed)}>{collapsed?<PanelLeftOpen/>:<PanelLeftClose/>}</button>
        <div className="sidenav" role="group" aria-label="Workspace navigation">
          {nav.map(([label, Icon, tone]) => (
            <button
              key={label}
              disabled={busy}
              aria-label={label}
              title={label}
              aria-current={page === label ? "page" : undefined}
              onClick={() => go(label)}
            >
              <GlassIcon icon={Icon} tone={tone as GlassTone} small/>
              <span>{label}</span>
            </button>
          ))}
          {plan && (
            <button
              disabled={busy}
              aria-current={page === "Strategy report" ? "page" : undefined}
              onClick={() => go("Strategy report")}
            >
              <GlassIcon icon={FileText} tone="violet" small/>
              <span>Strategy report</span>
            </button>
          )}
        </div>
        <div className="bottom"><Compass /><span>Founder workspace</span></div>
      </aside>
      <div className="body">
        <div className="bar">
          <span>Workspace</span>
          <ChevronRight />
          {page}
          <ThemeToggle/>
        </div>
        <div className="canvas">
          {busy && <BrandedLoader kind={page==="Project advisor"?"glass":"metal"} label="Preparing your results" compact/>}
          {page==="Overview" && <Suspense fallback={<BrandedLoader kind="glass" label="Opening overview"/>}><Overview navigate={go} openProject={id=>go("Project advisor",id)}/></Suspense>}
          {page==="Settings" && <section className="glass-panel settings-panel"><h1>Settings</h1><h2>Appearance</h2><label>Theme preference<select value={preference} onChange={e=>setPreference(e.target.value as "dark"|"light"|"system")}><option value="dark">Glacier dark</option><option value="light">Glacier light</option><option value="system">System preference</option></select></label><p>Theme preferences are saved on this device. Account sessions remain in memory; use the account bar to sign out.</p><h2>Privacy and evidence</h2><p>Local guarded planning is the default. Optional AI provider use requires the relevant explicit opt-in. Historical evidence and confirmed assumptions are labelled in results.</p><a href="/">Return to public website</a></section>}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          {notice && (
            <p role="status" className="success">
              {notice}
            </p>
          )}
          {page === "New analysis" && (
            <>
              <div className="hero">
                <div className="kicker">
                  <Sparkles /> STRATEGY STUDIO
                </div>
                <h1>What are you building?</h1>
                <p>Turn your business idea into a strategy you can test.</p>
              </div>
              <form
                className="composer"
                onSubmit={(e) => {
                  e.preventDefault();
                  generate(brief);
                }}
              >
                <fieldset disabled={busy}>
                  <textarea
                    aria-label="Describe your business"
                    required
                    minLength={10}
                    maxLength={10000}
                    placeholder="Describe your business, who it serves, and the problem you solve…"
                    value={brief.request.idea}
                    onChange={(e) =>
                      edit({
                        ...brief,
                        request: { ...brief.request, idea: e.target.value },
                      })
                    }
                  />
                  <div className="row">
                    <label className="geo">
                      <Globe2 />
                      <input
                        aria-label="Geography"
                        required
                        maxLength={200}
                        value={brief.request.geography}
                        onChange={(e) =>
                          edit({
                            ...brief,
                            request: {
                              ...brief.request,
                              geography: e.target.value,
                            },
                          })
                        }
                      />
                    </label>
                    <button
                      className="quiet"
                      type="button"
                      aria-expanded={advanced}
                      onClick={() => expand(!advanced)}
                    >
                      <SlidersHorizontal />
                      Assumptions
                    </button>
                    <button className="primary">
                      {busy ? "Preparing plan…" : "Analyze idea"}
                      <ArrowRight />
                    </button>
                  </div>
                  {advanced && (
                    <div className="details">
                      <ProfileFields profile={brief.profile} currency={brief.currency} change={profile=>edit({...brief,profile})}/>
                      <h3>Business profile</h3>
                      <div className="fields">
                        <label>
                          Plan name
                          <input
                            maxLength={200}
                            placeholder="Defaults to your opening line"
                            value={brief.title}
                            onChange={(e) =>
                              edit({ ...brief, title: e.target.value })
                            }
                          />
                        </label>
                        <label>
                          Delivery
                          <select
                            value={brief.strategy.delivery}
                            onChange={(e) =>
                              edit({
                                ...brief,
                                selected_model: null,
                                strategy: {
                                  ...brief.strategy,
                                  delivery: e.target.value,
                                },
                              })
                            }
                          >
                            {["digital", "physical", "hybrid"].map((x) => (
                              <option key={x}>{x}</option>
                            ))}
                          </select>
                        </label>
                        <label>
                          Currency
                          <input
                            required
                            pattern="[A-Z]{3}"
                            maxLength={3}
                            value={brief.currency}
                            onChange={(e) =>
                              edit({
                                ...brief,
                                currency: e.target.value.toUpperCase(),
                                profile:{...brief.profile, pilot_budget:null, budget_currency:null},
                              })
                            }
                          />
                        </label>
                      </div>
                      <div className="row">
                        {(Object.keys(checks) as (keyof typeof checks)[]).map(
                          (k) => (
                            <label className="check" key={k}>
                              <input
                                type="checkbox"
                                checked={brief.strategy[k]}
                                onChange={(e) =>
                                  edit({
                                    ...brief,
                                    selected_model: null,
                                    strategy: {
                                      ...brief.strategy,
                                      [k]: e.target.checked,
                                    },
                                  })
                                }
                              />
                              {checks[k]}
                            </label>
                          ),
                        )}
                      </div>
                      <label>
                        Industry, goals and constraints
                        <input
                          maxLength={3000}
                          value={brief.request.constraints}
                          onChange={(e) =>
                            edit({
                              ...brief,
                              request: {
                                ...brief.request,
                                constraints: e.target.value,
                              },
                            })
                          }
                          placeholder="Industry, target customers, resources, milestones…"
                        />
                      </label>
                      <h3>Illustrative financial inputs · {brief.currency}</h3>
                      <div className="fields">
                        {(Object.keys(costs) as (keyof typeof costs)[]).map(
                          (k) => (
                            <label key={k}>
                              {costs[k]}
                              <input
                                type="number"
                                required
                                min={k === "monthly_growth" ? -1 : 0}
                                max={
                                  k === "monthly_growth"
                                    ? 1
                                    : k === "monthly_units"
                                      ? 1e8
                                      : undefined
                                }
                                step={
                                  k === "monthly_units"
                                    ? 1
                                    : k === "monthly_growth"
                                      ? 0.0001
                                      : 0.01
                                }
                                value={brief.financials[k]}
                                onChange={(e) =>
                                  edit({
                                    ...brief,
                                    financials: {
                                      ...brief.financials,
                                      [k]: e.target.value,
                                    },
                                  })
                                }
                              />
                            </label>
                          ),
                        )}
                        {(
                          [
                            "downside_sales_factor",
                            "upside_sales_factor",
                          ] as const
                        ).map((k, i) => (
                          <label key={k}>
                            {i ? "Upside" : "Downside"} demand multiplier
                            <input
                              required
                              type="number"
                              min={i}
                              max={i + 1}
                              step=".01"
                              value={brief[k]}
                              onChange={(e) =>
                                edit({ ...brief, [k]: Number(e.target.value) })
                              }
                            />
                          </label>
                        ))}
                      </div>
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={brief.use_ai}
                          onChange={(e) =>
                            edit({ ...brief, use_ai: e.target.checked })
                          }
                        />
                        Send this brief and financial assumptions to the
                        configured AI provider for interpretation
                      </label>
                      <button className="primary">
                        {busy ? "Working…" : "Generate report"}
                        <ArrowRight />
                      </button>
                    </div>
                  )}
                </fieldset>
              </form>
              <div className="hint">
                {" "}
                {brief.use_ai
                  ? "AI provider requested"
                  : "Local planning"} · {brief.strategy.delivery} delivery ·{" "}
                {brief.currency} · Review illustrative assumptions before use
              </div>
              <div className="row exampleHeading">
                <h2>Try an example</h2>
                {brief.request.idea && (
                  <button
                    className="quiet"
                    disabled={busy}
                    onClick={() => edit(initial)}
                  >
                    <X />
                    Clear draft
                  </button>
                )}
              </div>
              <div className="examples">
                {examples.map(
                  (
                    { title, tag, icon: Icon, idea, delivery, stock, b2b },
                    i,
                  ) => (
                    <button
                      key={title}
                      data-glass-pop
                      disabled={busy}
                      onClick={() => {
                        edit({
                          ...initial,
                          title,
                          request: { ...initial.request, idea },
                          strategy: {
                            ...initial.strategy,
                            delivery,
                            has_inventory: stock,
                            serves_businesses: b2b,
                            recurring_need: i !== 2,
                          },
                        });
                        document.querySelector("textarea")?.focus();
                      }}
                    >
                      <GlassIcon icon={Icon} tone={(["amber","violet","mint"] as const)[i]??"cobalt"}/>
                      <ArrowUpRight />
                      <strong>{title}</strong>
                      <small>{tag}</small>
                    </button>
                  ),
                )}
              </div>
              <div className="footline">
                <Lightbulb />
                Compare five business models, explore cash flow and export a
                business plan.
              </div>
            </>
          )}
          <div hidden={!toolEntries[page]}>{manual(manualEntry,entryRevision)}</div>
          {page === "Guarded tools" && <GuardedTools />}
          {page === "Project advisor" && <Suspense fallback={<BrandedLoader kind="glass" label="Opening advisor"/>}><ProjectAdvisor initialProjectId={projectStart}/></Suspense>}
          {page === "My projects" && <Suspense fallback={<BrandedLoader kind="glass" label="Opening projects"/>}><MyProjects openAdvisor={id=>go("Project advisor",id)}/></Suspense>}
          {page === "Guide" && (
            <section>
              <h1>From idea to first test</h1>
              <p>
                Describe the buyer and the problem. Pick an example to see how
                delivery and inventory change the rankings.
              </p>
              <p>
                Open Assumptions to enter your own costs, goals and sales
                volumes. For subscriptions use paid account-months. For
                marketplaces enter commission per transaction. A growth fraction
                of 0.05 means 5% monthly.
              </p>
              <p>
                Local planning uses rules and retrieves internal reference
                notes. Enable the provider only if you agree to send your brief
                and projections externally. Review the sources and assumptions
                before acting.
              </p>
              <p>
                Save a snapshot to revisit it or download a PDF. Drafts
                disappear when you reload. In single-user mode everyone using
                this server shares history. Use accounts before sharing access.
              </p>
              <button onClick={() => go("New analysis")}>
                Start planning <ArrowRight />
              </button>
            </section>
          )}
          {page === "Saved plans" && (
            <>
              <div className="row">
                <h1>Saved plans</h1>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => {
                    edit(initial);
                    go("New analysis");
                  }}
                >
                  <Plus />
                  New plan
                </button>
              </div>
              <input
                type="search"
                aria-label="Search this page"
                placeholder="Search this page by name or location"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
              {(busy || (!historyLoaded && !error)) && <p role="status">Loading saved plans…</p>}
              {historyLoaded && !busy && !rows.length && !error && <p>No plans on this page.</p>}
              {rows
                .filter((r) =>
                  (r.title + " " + r.geography)
                    .toLowerCase()
                    .includes(query.toLowerCase()),
                )
                .map((r) => (
                  <article key={r.id} className="row">
                    <div>
                      <h3>{r.title}</h3>
                      {r.geography} ·{" "}
                      {new Date(r.created_at).toLocaleDateString()}
                    </div>
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => revisit(r.id)}
                    >
                      Open
                    </button>
                    <button
                      className="quiet"
                      disabled={busy}
                      aria-label={"Delete " + r.title}
                      onClick={() => {
                        if (confirm("Delete this saved snapshot?"))
                          run(async () => {
                            const res = await apiFetch(
                              "/api/v1/saved-plans/" + r.id,
                              { method: "DELETE" },
                            );
                            if (!res.ok) throw Error("Delete failed");
                            await load(offset);
                          });
                      }}
                    >
                      <Trash2 />
                    </button>
                  </article>
                ))}
              <div className="row">
                <button
                  disabled={busy || !offset}
                  onClick={() => load(offset - 20)}
                >
                  Previous
                </button>
                <button
                  disabled={busy || rows.length < 20}
                  onClick={() => load(offset + 20)}
                >
                  Next
                </button>
              </div>
            </>
          )}
          {page === "Strategy report" && plan && (
            <>
              <small>{plan.grounded.analysis.assumptions[0]}</small>
              <h1>{plan.title}</h1>
              <div className="row">
                <button
                  className="quiet"
                  disabled={busy}
                  onClick={() => {
                    go("New analysis");
                    expand(true);
                  }}
                >
                  Edit assumptions
                </button>
                <button
                  disabled={busy || !!savedSnapshotId}
                  onClick={() =>
                    run(async () => {
                      const saved = await post<{id:string;plan:Report}>("saved-plans", payload(plan));
                      setSavedSnapshotId(saved.id);
                      show(saved.plan);
                      say("Snapshot saved. Find it in Saved plans.");
                    })
                  }
                >
                  <Check />
                  {savedSnapshotId ? "Snapshot saved" : "Save plan"}
                </button>
                <button
                  disabled={busy}
                  onClick={() => run(() => savedSnapshotId ? downloadSaved(savedSnapshotId) : downloadPlan(payload(plan)))}
                >
                  <FileText />
                  Export PDF
                </button>
              </div>
              <div className="tabs">
                {tabs.map((x) => (
                  <button
                    key={x}
                    aria-pressed={tab === x}
                    onClick={() => select(x)}
                  >
                    {x}
                  </button>
                ))}
              </div>
              <Results
                key={plan.title}
                p={plan}
                tab={tab}
                busy={busy}
                choose={(m) => generate({ ...brief, selected_model: m })}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function Results({
  p,
  tab,
  busy,
  choose,
}: {
  p: Report;
  tab: string;
  busy: boolean;
  choose: (model: string) => void;
}) {
  const [idx, pick] = useState(1),
    a = p.grounded.analysis,
    c = p.scenarios[idx],
    on = (x: string) => tab === x || tab === "Full plan";
  return (
    <section className="report">
      {on("Decisions") && <StrategyDecisions data={p.decision_brief}/>}
      {on("Overview") && (
        <>
          <h2>Executive summary</h2>
          <p>{a.summary}</p>
          <div className="fields">
            {[
              ["Selected model", p.selected_model || p.strategies[0].model],
              [
                "Year 1 revenue",
                p.currency + " " + fmt(p.projection.total_revenue),
              ],
              [
                "Closing cash",
                p.currency + " " + fmt(p.projection.closing_cash),
              ],
            ].map(([k, v]) => (
              <article key={k}>
                <small>{k}</small>
                <h3>{v}</h3>
              </article>
            ))}
          </div>
          <h3>Founder brief</h3>
          <p>
            {p.request.idea} · {p.request.geography}
          </p>
          <p>{p.request.constraints}</p>
          <h3>Assumptions</h3>
          {a.assumptions.map((s, i) => (
            <p key={i}>{s}</p>
          ))}
          <h3>Questions to validate</h3>
          {a.validation_questions.map((s, i) => (
            <p key={i}>{s}</p>
          ))}
        </>
      )}
      {on("Models") && (
        <>
          <StrategyChart models={p.strategies} />
          <div className="fields">
            {p.strategies.map((m) => (
              <article key={m.model}>
                <h3>{m.model}</h3>
                <p>{m.reasons.join(". ")}</p>
                <p>{trade[m.model]}</p>
                <button
                  disabled={busy || m.model === p.selected_model}
                  onClick={() => choose(m.model)}
                >
                  {m.model === p.selected_model ? "Selected" : "Use model"}
                </button>
              </article>
            ))}
          </div>
        </>
      )}
      {on("Audience") && (
        <>
          <h2>Potential customers</h2>
          {a.audiences.map((x, i) => (
            <article key={i}>
              <h3>{x.segment}</h3>
              <p>{x.needs.join(" · ")}</p>
              {x.validation_method}
            </article>
          ))}
        </>
      )}
      {on("Pricing") && (
        <>
          <h2>Pricing tests</h2>
          {a.monetization.map((x, i) => (
            <article key={i}>
              <h3>{x.revenue_model}</h3>
              <p>{x.pricing_approach}</p>
              {x.assumptions.join(" ")}
            </article>
          ))}
        </>
      )}
      {on("Go-to-market") && (
        <>
          <h2>Launch and scale</h2>
          {a.launch_steps.map((x, i) => (
            <article key={i}>
              <small>
                {i + 1} / {x.channel}
              </small>
              <h3>{x.action}</h3>
              {x.success_metric}
            </article>
          ))}
        </>
      )}
      {on("Risks") && (
        <>
          <h2>Risk register</h2>
          {a.risks.map((x, i) => (
            <article key={i}>
              <strong>
                {x.category} · {x.likelihood} likelihood · {x.impact} impact
              </strong>
              <h3>{x.description}</h3>
              {x.mitigation}
            </article>
          ))}
        </>
      )}
      {on("Financials") && (
        <>
          <h2>12-month outlook · {p.currency}</h2>
          <div className="fields">
            {Object.entries(p.financial_inputs).map(([k, v]) => (
              <div key={k}>
                {k.replaceAll("_", " ")} <strong>{v}</strong>
              </div>
            ))}
          </div>
          {c && (
            <>
              <CashChart scenarios={p.scenarios} />
              <div className="row">
                {p.scenarios.map((s, i) => (
                  <button
                    key={s.name}
                    aria-pressed={idx === i}
                    onClick={() => pick(i)}
                  >
                    {s.name} ×
                    {[p.downside_sales_factor, 1, p.upside_sales_factor][i]}
                  </button>
                ))}
              </div>
              <p>
                Monthly break-even ·{" "}
                {c.break_even_units ?? "Unreachable at this margin"}{" "}
                {c.break_even_units !== null ? "units" : ""}
              </p>
              {c.first_negative_cash_month !== null && (
                <p className="error">
                  Cash shortfall in month {c.first_negative_cash_month}
                </p>
              )}
            </>
          )}
          <div className="table-wrap">
            <table aria-label="Monthly financial projection">
              <thead>
                <tr>
                  {[
                    "Month",
                    "Units",
                    "Revenue",
                    "Variable cost",
                    "Fixed cost",
                    "Operating flow",
                    "Closing cash",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(c?.projection ?? p.projection).months.map((m) => (
                  <tr key={m.month}>
                    {Object.values(m).map((v, i) => (
                      <td key={i}>{fmt(v)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Annual revenue {fmt((c?.projection ?? p.projection).total_revenue)}{" "}
            · Operating cash flow{" "}
            {fmt((c?.projection ?? p.projection).total_operating_cash_flow)}
          </p>
        </>
      )}
      {on("Sources") && (
        <>
          <h2>Retrieved notes</h2>
          <p>Internal guidance for experiments. Local demand is unverified.</p>
          {p.grounded.evidence.map((e) => (
            <article key={e.evidence_id}>
              <small>
                {e.evidence_id} ·{" "}
                {p.grounded.citations.includes(e.evidence_id)
                  ? "Cited"
                  : "Related"}
              </small>
              <h3>{e.title}</h3>
              <p>{e.excerpt}</p>
              {e.scope && <p><small>{e.scope}</small></p>}
              <small>
                <a href={e.url} target="_blank" rel="noreferrer">Source</a> · {e.source_id}
              </small>
            </article>
          ))}
          {p.limitations.map((x) => (
            <p key={x}>{x}</p>
          ))}
        </>
      )}
    </section>
  );
}

