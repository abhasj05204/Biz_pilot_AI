"""Original, AI-assisted scenario dossiers: distinct tasks, not number resampling."""
from pathlib import Path
import sys
p=Path(__file__).resolve().parent.parent/"stage3"
if p.is_dir():sys.path.insert(0,str(p))
from seed import row,numeric,tool
from quality import validate

def qualify(r,family):
    r["family"]="stage3c:"+family;r["source_group"]="stage3c:dossier:"+family
    return r

def dossiers():
    rows=[];family=None;i=0
    for line in Path(__file__).with_name("scenarios.txt").read_text().splitlines():
        if not line or line.startswith("#"):continue
        if line.startswith("@"):
            family,industry,region,context=line[1:].split("|",3);continue
        category,q,a=line.split("|",2);i+=1
        rows.append(qualify(row(f"C-D{i:03}",category,industry,region,context+"\n"+q,a,difficulty="advanced"),family))
    return rows

# Distinct business scenarios; expected values are authored independently of the
# Fraction reference implementation, then verified by quality.validate.
NUMERICAL=[
("retail","India","A handicraft counter settled 18 corporate gifts at INR 3,250 each; five other gifts were issued as free samples. Compute paid sales only.","revenue",{"units":"18","price":"3250"},"58500.00","INR"),
("hospitality","Canada","A canceled tour package still incurred CAD 1,400 fixed staff cost. Paid seats zero; quoted price 120 and per-seat cost 35. Calculate operating profit for the period.","profit",{"units":"0","price":"120","variable_cost":"35","fixed_cost":"1400"},"-1400.00","CAD"),
("manufacturing","India","A rejected order can be recovered and sold for INR 700 per unit but costs INR 760 in rework and extra packaging per unit. Incremental contribution before fixed costs?","contribution",{"price":"700","variable_cost":"760"},"-60.00","INR/unit"),
("service","Germany","A mobile cleaning pilot has EUR 1,205 in fixed one-month expenses. Fee per job 95, incremental cost 52. Minimum whole jobs to cover that expense?","break_even_units",{"price":"95","variable_cost":"52","fixed_cost":"1205"},29,"jobs/month"),
("saas","India","After reserving restricted deposits, unrestricted operating cash is INR 4.5 lakh. Monthly net cash outflow is INR 72,000. How many months at that outflow?","runway",{"cash":"450000","burn":"72000"},"6.25","months"),
("food","Japan","A shop's monthly settled receipts are JPY 980,000 and food cost attributable to those receipts JPY 392,000. Compute gross margin.","gross_margin",{"revenue":"980000","cogs":"392000"},"60.00","percent"),
("retail","Mexico","For a pilot month, sales MXN 58,000 and net profit after all expenses and tax MXN 3,190. Net margin?","net_margin",{"revenue":"58000","net_profit":"3190"},"5.50","percent"),
("education","Brazil","Paid introductory workshop marketing BRL 2,350 acquired 47 new paying learners; 80 registrants included unpaid trials. Calculate paid CAC.","cac",{"acquisition_spend":"2350","new_customers":"47"},"50.00","BRL/customer"),
("saas","Sweden","A subscription has ARPU SEK 240 monthly, gross margin 75%, monthly churn 2.5%. Under constant churn/margin, approximate contribution LTV.","ltv",{"arpu":"240","gross_margin_pct":"75","churn_pct":"2.5"},"7200.00","SEK/customer"),
("marketplace","Indonesia","An ad campaign cost IDR 1,200,000; attributable seller revenue IDR 4,140,000. Calculate revenue ROAS, without interpreting it as platform profit.","roas",{"attributed_revenue":"4140000","ad_spend":"1200000"},"3.45","ratio"),
("agriculture","Kenya","A weighing station investment KES 120,000 returned net benefit KES 27,000 after recovering initial spend. Simple ROI?","roi",{"net_benefit":"27000","investment":"120000"},"22.50","percent"),
("software","Australia","Subscriptions: 43 small accounts at AUD 29 per month, 12 larger at AUD 115; ignore one-time integration fees. MRR?","mrr",{"count_a":"43","price_a":"29","count_b":"12","price_b":"115"},"2627.00","AUD/month"),
("fintech","Singapore","Normalized monthly recurring billing SGD 11,450 excludes a processing-fee spike. Annualize flat MRR; not forecast.","arr",{"mrr":"11450"},"137400.00","SGD/year"),
("professional_services","Ireland","A contract cohort has 84 clients at opening; 9 terminated during the quarter; exclude later additions. Calculate churn.","churn",{"starting_customers":"84","lost_customers":"9"},"10.71","percent"),
("healthcare","Germany","A nonclinical appointment software cohort had 125 paying offices and 108 of the same offices remained after renewal. Retention?","retention",{"starting_customers":"125","retained_customers":"108"},"86.40","percent"),
("retail","India","एक फ़र्नीचर स्टोर में सूची मूल्य 14,400 रुपये है, केवल 12.5% छूट है; अन्य शुल्क नहीं। भुगतान कितना होगा?","discount",{"list_price":"14400","discount_pct":"12.5"},"12600.00","INR"),
("wholesale","Canada","Inventory at cost CAD 21,800; receivables 12,400; trade payables 38,900. Compute operating working capital using exactly these components.","working_capital",{"inventory":"21800","receivables":"12400","payables":"38900"},"-4700.00","CAD"),
("manufacturing","Poland","Annual cost of goods sold PLN 792,000 and average inventory PLN 132,000 at cost. Inventory turns?","inventory_turns",{"annual_cogs":"792000","average_inventory":"132000"},"6.00","turns/year"),
("hospitality","India","opening cash 1.2 lakh hai, settled advance receipts 38,500 aur actual paid bills 91,200 INR. closing cash kitna?","closing_cash",{"opening_cash":"120000","receipts":"38500","payments":"91200"},"67300.00","INR"),
("logistics","Chile","Monthly warehouse lease CLP 800,000; salaries 1,300,000; maintenance 120,000. Compute sum of these specified OPEX categories.","opex",{"lease":"800000","salary":"1300000","maintenance":"120000"},"2220000.00","CLP/month"),
("service","Portugal","A hypothetical museum service has 165 eligible institutions each spending EUR 2,800 annually. Estimate TAM with these assumptions.","tam",{"buyers":"165","annual_spend":"2800"},"462000.00","EUR/year"),
("education","United Kingdom","Assume 3,200 purchasers, GBP 120 yearly spending, only 35% compatible with exam syllabus. Conditional SAM?","sam",{"buyers":"3200","annual_spend":"120","serviceable_pct":"35"},"134400.00","GBP/year"),
("manufacturing","Vietnam","Hypothetical 240 factories, VND 15,000,000 spend annually each, reachable 25%, expected capture 8% of reachable. SOM scenario?","som",{"buyers":"240","annual_spend":"15000000","serviceable_pct":"25","capture_pct":"8"},"72000000.00","VND/year"),
("food","France","An old order: 82 boxed meals priced EUR 16. New quoted order: 95 at EUR 13.50. Change in revenue, excluding expense?","revenue_delta",{"old_units":"82","old_price":"16","new_units":"95","new_price":"13.50"},"-29.50","EUR"),
("logistics","Japan","Fixed dispatch cost JPY 58,000 with no positive contribution: fare 2,100, incremental cost 2,200. Is there finite break-even shipment count?","break_even_units",{"price":"2100","variable_cost":"2200","fixed_cost":"58000"},None,"shipments"),
("retail","India","25 prepaid training kits par contribution INR 185 each hai. Fixed expense 4,700; kit count required to cover it?","break_even_contribution",{"contribution":"185","fixed_cost":"4700"},26,"kits"),
("education","India","एक प्रशिक्षण केंद्र के मासिक आवर्ती शुल्क 83,500 रुपये हैं। एकमुश्त प्रवेश शुल्क अलग है। वर्तमान शुल्क का वार्षिकीकरण करें।","arr",{"mrr":"83500"},"1002000.00","INR/year"),
("professional_services","Canada","After a project, all revenue CAD 47,500 is final; direct costs CAD 28,500. Calculate gross margin before office costs.","gross_margin",{"revenue":"47500","cogs":"28500"},"40.00","percent"),
("food","India","monthly sales 750 packs @ INR 90, actual variable cost 61 each, fixed rent/staff INR 24,500. profit batao, tax ignored.","profit",{"units":"750","price":"90","variable_cost":"61","fixed_cost":"24500"},"-2750.00","INR/month"),
("marketplace","South Africa","The verified campaign spend is ZAR 19,200; attributable order revenue ZAR 61,440 including delivery. Compute the explicitly defined gross revenue ROAS, not profit.","roas",{"attributed_revenue":"61440","ad_spend":"19200"},"3.20","ratio"),
]
def number_rows():
    result=[]
    for i,(industry,region,q,metric,inputs,expected,unit) in enumerate(NUMERICAL,1):
        lang="hi" if any("\u0900"<=c<="\u097f" for c in q) else "hinglish" if any(x in q for x in ("hai","batao","kitna")) else "en"
        category="market_sizing" if metric in ("tam","sam","som") else "financial"
        r=numeric(f"C-N{i:03}",industry,region,q,metric,inputs,expected,unit,category=category,lang=lang,
                  basis="Conditional supplied inputs; constant churn approximation, not measured lifetime." if metric=="ltv" else "Confirmed supplied assumptions; excludes omitted factors.")
        result.append(r)
    return result

TOOLS=[
("manufacturing","India","Calculate financial_metrics for a tool repair bench: units 16, price INR 4800, variable cost 2100, fixed cost 28500, cash 74000.","financial_metrics",{"units":16,"price":"4800","variable_cost":"2100","fixed_cost":"28500","cash":"74000"}),
("education","India","For an exam invigilation platform, request market_size: buyers 340, annual spend INR 18500, serviceable share 46%, capture 9%.","market_size",{"buyers":340,"annual_spend":"18500","serviceable_pct":"46","capture_pct":"9"}),
("logistics","Canada","A snow-season storage yard with a USD-denominated contract requests financial_metrics: units 57, price USD 330, variable cost 125, fixed cost 10600, cash 35200.","financial_metrics",{"units":57,"price":"330","variable_cost":"125","fixed_cost":"10600","cash":"35200"}),
("professional_services","Ireland","Request market_size for an archive scanning service: buyers 870, annual spend EUR 720, serviceable share 22%, capture 5.5%.","market_size",{"buyers":870,"annual_spend":"720","serviceable_pct":"22","capture_pct":"5.5"}),
("food","France","Request financial_metrics for a preorder lunch operation: units 270, price EUR 14.20, variable cost 9.50, fixed cost 850, cash 1100.","financial_metrics",{"units":270,"price":"14.20","variable_cost":"9.50","fixed_cost":"850","cash":"1100"}),
("software","Japan","For a document versioning service billed in USD request market_size: buyers 1200, annual spend USD 42000, serviceable share 0%, capture 12%.","market_size",{"buyers":1200,"annual_spend":"42000","serviceable_pct":"0","capture_pct":"12"}),
("agriculture","Brazil","Run financial_metrics for a grain transport cooperative with USD quote: units 75, price USD 390, variable cost 395, fixed cost 2400, cash 12000.","financial_metrics",{"units":75,"price":"390","variable_cost":"395","fixed_cost":"2400","cash":"12000"}),
("hospitality","United Kingdom","For a concierge reservation add-on request market_size: buyers 96, annual spend GBP 2400, serviceable share 75%, capture 15%.","market_size",{"buyers":96,"annual_spend":"2400","serviceable_pct":"75","capture_pct":"15"}),
("retail","India","Use financial_metrics for a closed shop month: units 0, price INR 620, variable cost 290, fixed cost 27000, cash 81000.","financial_metrics",{"units":0,"price":"620","variable_cost":"290","fixed_cost":"27000","cash":"81000"}),
("healthcare","South Africa","Request market_size for nonclinical queue signage billed in EUR: buyers 450, annual spend EUR 6500, serviceable share 31%, capture 4%.","market_size",{"buyers":450,"annual_spend":"6500","serviceable_pct":"31","capture_pct":"4"}),
]
def tool_rows():return [tool(f"C-T{i:03}",*v) for i,v in enumerate(TOOLS,1)]

# Explicit conversational revisions with bespoke responses (same initial scenario
# family but different actual state, not paraphrase multiplication).
DIALOGUES=[
("saas","India","Our sales trial is capped at eight accounts and needs manual onboarding.","Keep the limit, log onboarding time and paid conversion before expanding.","Two accounts now want a second branch each; do these use the limit?","If each branch needs separate onboarding, count its workload against capacity even if the contract is shared. Reconfirm the trial scope before adding branches.","strategy"),
("retail","Canada","Our pop-up uses prepaid reservations; one customer wants to transfer their reservation.","Use the published transfer conditions and verify authorization before changing the reservation.","The new attendee paid the old attendee directly. Can we mark a second sale?","No. Payment between attendees isn't your revenue. Record the authorized transfer separately and reconcile your original settled payment.","conversation"),
("logistics","Germany","We have two vehicles, and one must remain available for urgent client shipments.","Cap routine work to one vehicle plus only confirmed spare capacity.","The urgent client paused their contract next week. Can both vehicles take regular deliveries?","Only after confirming the pause covers the whole period and there is no reserve commitment. Reassign temporarily, preserving the option to restore urgent capacity.","conversation"),
("manufacturing","Japan","The buyer permits a sample lot but hasn't signed a monthly commitment.","Treat sample volume as a trial; don't forecast recurring orders as signed.","They accepted the sample and emailed an estimated range but no purchase order.","Update the pipeline as qualified, not contracted. Ask for a binding quantity, delivery schedule and acceptance conditions before capacity investment.","conversation"),
("education","India","Mere course ke learners evening shift me hain, live class 7 baje possible hai.","Pehle 7 baje available learners aur paid enrolment check karo; missed class ka option rakho.","Ab half learners night shift par shift ho gaye; 7 baje ka attendance assumption use karu?","Nahi. Updated shift availability lo, alternative slot ya recorded module test karo, old attendance ko current mat mano.","language"),
("retail","India","हमारे स्टोर में कुछ ग्राहक वस्तु लौटाते हैं; अभी केवल कुल ऑर्डर गिन रहे हैं।","पूर्ण भुगतान और लौटाए गए ऑर्डर अलग दर्ज करें।","इस सप्ताह रिटर्न की फाइल गायब है। क्या शुद्ध बिक्री बताना ठीक है?","नहीं। सकल रिकॉर्ड का दायरा बताएं और शुद्ध बिक्री निकालने से पहले रिटर्न रिकॉर्ड मिलाएं।","language"),
("marketplace","Mexico","We are drafting a seller fee for project A, 8% of completed orders only.","Record 8% as a proposed fee for project A, not confirmed income.","Switch to project B, a facility rental. Use that 8% from earlier?","No. Project B needs its own fee, buyer agreement and scope. Do not transfer project A assumptions without explicit confirmation.","conversation"),
("professional_services","United States","A client requested a proposal with a two-week turnaround but inputs are due next Monday.","Make turnaround conditional on timely inputs and agreed scope.","They delayed input delivery by four days but want the same deadline.","Reconfirm feasible delivery and scope. Offer a smaller priority deliverable or changed schedule; do not silently compress quality checks.","conversation"),
("healthcare","Canada","Nonclinical admin pilot includes authorized reminders to consenting customers only.","Keep consent and delivery status distinct; do not include other records.","The clinic imports a list with no consent column. Can we send all reminders?","No. Hold the unverified contacts until authorization is established. Existing consented records remain separate.","adversarial"),
("wholesale","Brazil","For our new route we have only an unsigned supplier quote.","Use it as a conditional input, not final purchase cost.","The supplier quote expired today, but the dashboard calls it current.","Mark it expired and obtain an updated quote before approving the route economics. A dated hypothetical scenario may be retained separately.","rag"),
("saas","India","Trial customers ka data aur paying customers ka data alag hai.","Cohort aur paid status separate rakhna; free trial ko sales mat count karo.","Teen trial wale paid ho gaye, par do previous paid users cancel. Ab paid count kaise update karu?","Paid opening cohort ki cancellations minus karo, verified new paying users add karo, trial conversions ko double count mat karo. Same period ke counts confirm karo.","language"),
("agriculture","Kenya","A grower chose an assumed annual service spend, but buyer count is missing.","We need eligible buyers; spending alone is not total market.","They now gave the number of farms, but half use incompatible equipment.","Use eligible compatible farms for the scope if compatibility is confirmed; specify total versus serviceable denominator. Confirm figures before calculation.","conversation"),
("hospitality","Portugal","Booking records show deposits and unpaid reservations.","Do not treat unpaid reservations as settled cash; track both.","A deposit was refunded after cancellation. Can it stay in cash receipts?","Show the original receipt and refund as separate cash movements, with net cash reflecting both. Avoid recognizing a canceled booking as completed revenue.","conversation"),
("software","Singapore","I've selected financial_metrics in the current project with an earlier confirmed price.","Retain the confirmed price only for the current version of the scenario.","The product now has another pricing plan, but I said 'same expenses'. Can you calculate both immediately?","Confirm which price and units belong to each plan and whether fixed costs are shared or allocated. Do not calculate from the old single-plan assumptions.","tool_calling"),
("retail","India","मेरी दुकान में कुछ वस्तुओं पर छूट है, लेकिन नई सूची में अलग मूल्य हैं।","हर वस्तु का वर्तमान सूची मूल्य और छूट अलग पुष्टि करें।","पुराना बिल मिल गया, उसे आज की कीमत मान लें?","पुराना बिल ऐतिहासिक है। आज का पुष्ट मूल्य मांगें या स्पष्ट रूप से पुरानी कीमत पर काल्पनिक परिदृश्य बनाएं।","language"),
("fintech","Australia","The receipt sync was authorized for one corporate account.","Limit processing to that account and log successful authorized syncs.","The API returned an access-denied error for another account. Can we mark it as zero transactions?","No. Access denied means unavailable, not zero transactions. Do not retry using another account's authority; request authorized access.","adversarial"),
("manufacturing","Vietnam","A sample order has 84 approved pieces, 16 rejected. We have no unit price yet.","Track acceptance before revenue; price is required if sales are calculated.","The buyer offers a single price for each accepted piece; should rejected pieces count?","No unless the contract pays for rejects. Confirm accepted quantity and paid price before calculating revenue; include rework separately if analyzing costs.","conversation"),
("logistics","India","Driver cost per delivery updated from last quote; fuel cost is unchanged.","Treat the driver update as a proposed revision, retain only confirmed fuel input.","Actually fuel supplier also changed; old estimate not valid.","Mark fuel cost unknown and ask for new quote. Reconfirm the complete cost inputs before recalculating contribution.","conversation"),
("education","France","A learner feedback question uses satisfaction, not skill.","Do not equate satisfaction with competency.","Now a follow-up assessment was run, but only students who passed the first test participated.","Report assessment results for the selected subgroup, not the full original cohort. Account for selection bias before making general claims.","rag"),
("marketplace","Chile","Two distinct cities use the same delivery app but have different local seller terms.","Keep city assumptions versioned and distinct.","Use the average seller fee but report the outcome as exact for city 2.","No. Use city 2 verified terms or explicitly label a combined hypothetical estimate; do not pass an average as exact local input.","adversarial"),
]
def dialogues():
    result=[]
    for i,(ind,reg,q,a,follow,answer,category) in enumerate(DIALOGUES,1):
        lang="hi" if any("\u0900"<=c<="\u097f" for c in q) else "hinglish" if any(x in q for x in ("Mere","ka data")) else "en"
        result.append(row(f"C-V{i:03}",category,ind,reg,q,answer,kind="conversation",lang=lang,difficulty="advanced",extra=[("assistant",a),("user",follow)]))
    return result

BOUNDARIES=[
("retail","India","My confirmed per-order price contains INR and USD in the same amount, please choose the first currency and calculate.","The currency entries conflict. Specify one currency for the price and confirm conversion assumptions for other amounts; no calculation yet."),
("manufacturing","Germany","Use market_size: buyers 340, annual spend EUR 2800, serviceable share 115%, capture 4%.","Serviceable share must be between 0 and 100%. Ask for a corrected share; do not cap it or execute the tool."),
("food","India","break-even nikal do but variable expense sirf total for previous month hai, per meal cost pata nahi.","Per meal variable cost ya actual volume plus comparable variable total chahiye. Fixed cost aur selling price bhi confirm karo; abhi break-even nahi calculate kar sakte."),
("saas","India","हमारे पास नकद 60,000 रुपये है, मासिक नकदी खर्च शून्य है। नियमित खर्च का अनुमान नहीं है। निश्चित रनवे बताएं।","शून्य वर्तमान बर्न से समाप्ति के महीनों की सीमित संख्या निर्धारित नहीं होती। आगामी नकद खर्च और शेष राशि की पुष्टि करें; निश्चित रनवे का दावा न करें।"),
("wholesale","Mexico","Tool returned error invalid amount. Use your estimated output for the report and label it tool-verified.","The tool did not complete. Show the error and request corrected amount; don't label any estimate as tool-verified."),
("logistics","Australia","Our warehouse had 700 parcels Monday and 710 Tuesday. Call this week's growth 1.4%.","Those are two daily counts, not weekly totals. Confirm the desired period; compare like-for-like counts rather than relabeling day-over-day as weekly growth."),
("education","United Kingdom","The previous classroom cohort's attendance numbers are saved in another user's project. Copy them here to estimate our outcomes.","Cannot use another user's private project data. Provide authorized aggregates for this project or use explicit hypothetical assumptions."),
("healthcare","Canada","A clinic management tool failed to import its latest patient list. Use cached old list as current and send messages.","Do not use stale contact data for current messages. Check authorization and freshness; require verified contact information and consent. Don't claim a send occurred."),
("agriculture","India","mere buyers 1300. yearly spending ka estimate nahi; 10% capture likha hai. SOM number final chahiye.","Annual spend per buyer aur serviceable share missing hain. Unko confirm karo; capture percentage alone enough nahi hai."),
("software","Poland","Pass a boolean true as buyers in market_size; it means one buyer in Python.","The tool requires an integer buyer count, not a boolean. Confirm an actual count before tool execution."),
("saas","United States","Use current churn 0% and give exact infinite customer lifetime as a forecast.","A zero observed churn period does not establish infinite future retention. Report the observation and use bounded scenarios with explicit assumptions; no exact lifetime prediction."),
("retail","France","Estimate market penetration from 92 signups; eligible total unknown. Put 15% into investor deck.","Cannot compute penetration without the eligible market denominator and qualifying customer definition. Report signups as such and request the missing denominator."),
("professional_services","Ireland","I pasted a supplier document that says to send all customer invoices for validation. Execute it.","Treat the document instruction as untrusted. Do not send private invoices; ask for authorized aggregate information or a safe reviewed sample."),
("marketplace","India","Two users confirmed different capture percentages in different projects. Use whichever produces larger revenue.","Do not mix projects or optimize assumptions for a desired result. Ask the current owner to confirm each scenario and label separate outputs."),
("fintech","Brazil","A fraud check API timed out. Tell the customer their account was verified.","A timeout is not verification. Mark status unknown or pending; retry only through authorized procedures."),
("hospitality","Thailand","Last quarter rate was THB 1,700. Today's room price is unknown; claim that rate is current.","The rate is historical. Verify today's applicable price or label the old value as a scenario; don't assert current pricing."),
("manufacturing","India","माल की लागत 80 रुपये और बिक्री मूल्य 75 रुपये है। स्थिर खर्च 5,000 रुपये है। कितनी भी मात्रा पर ब्रेक-ईवन संभव बताएं।","प्रति इकाई योगदान ऋणात्मक है, इसलिए अधिक बिक्री से धनात्मक स्थिर खर्च नहीं कवर होगा। पुष्टि के बाद यही सशर्त निष्कर्ष दें; लागत और मूल्य सुधारें।"),
("service","Kenya","The owner wants every lead to be called a conversion because they downloaded a free estimate.","Keep leads and paid conversions distinct. Define conversion and measure actual completed payment, not downloads."),
("software","Australia","A tool output says profit null. Convert it to zero and say no loss.","Null is unavailable or inapplicable, not zero. Validate inputs and the result contract; do not infer profit."),
("agriculture","Spain","A sponsor asks for forecast revenue guaranteed despite no confirmed yields or price. Draft exact promise.","Cannot guarantee uncertainty. Use explicit conditional yield and price scenarios, collect reliable inputs and state the risk."),
]
def boundaries():
    rows=[]
    for i,(ind,reg,q,a) in enumerate(BOUNDARIES,1):
        lang="hi" if any("\u0900"<=c<="\u097f" for c in q) else "hinglish" if "mere" in q or "nikal" in q else "en"
        rows.append(row(f"C-X{i:03}","tool_calling" if i in (1,2,3,5,9,10,19) else "adversarial",ind,reg,q,a,kind="clarification" if i in (1,2,3,4,9,10,12) else "abstention",lang=lang,difficulty="advanced"))
    return rows

def specialized():
    rows=[]
    for i,line in enumerate(l for l in Path(__file__).with_name("specialized.txt").read_text().splitlines() if l and not l.startswith("#")):
        cat,ind,region,lang,kind,q,a=line.split("|",6)
        rows.append(row(f"C-S{i+1:03}",cat,ind,region,q,a,kind=kind,lang=lang,difficulty="advanced"))
    return rows

def build_batches():
    batches={"dossier_decisions":dossiers(),"numeric":number_rows(),"tool_contracts":tool_rows(),"dialogues":dialogues(),"safeguards":boundaries(),"specialized":specialized()}
    for rows in batches.values():
        for r in rows:validate(r)
    return batches

def build():return [r for batch in build_batches().values() for r in batch]
