"""New scenario authorship, not parameter resampling."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
if (HERE.parent/"stage3").is_dir():sys.path.insert(0,str(HERE.parent/"stage3"))
from seed import row,numeric,tool
from quality import validate
NUM=[
("energy","India","A solar cleaning team sold 240 visits this quarter at INR 680, variable expense INR 240, quarterly fixed outlay INR 72,000. Find quarter operating profit.","profit",{"units":"240","price":"680","variable_cost":"240","fixed_cost":"72000"},"33600.00","INR/quarter"),
("construction","Germany","A crane rental shift sells for EUR 750 and direct operator/fuel cost totals EUR 310. Find contribution per shift before overhead.","contribution",{"price":"750","variable_cost":"310"},"440.00","EUR/shift"),
("waste_management","Kenya","A recycling center has KES 240,000 unrestricted cash with confirmed net monthly cash burn of KES 32,000. If burn stays constant, runway?","runway",{"cash":"240000","burn":"32000"},"7.50","months"),
("media","Canada","A captioning studio's annual revenue is CAD 72,400 and directly attributable freelancer cost CAD 39,820. Gross margin percentage?","gross_margin",{"revenue":"72400","cogs":"39820"},"45.00","percent"),
("human_resources","India","मेरी भर्ती सेवा ने इस अभियान पर 87,500 रुपये खर्च किये और ठीक 70 नये भुगतानकर्ता ग्राहक मिले। प्रति नये ग्राहक की लागत निकालें।","cac",{"acquisition_spend":"87500","new_customers":"70"},"1250.00","INR/customer"),
("insurance","United Kingdom","A brokerage admin subscription has 37 offices at GBP 92 and 14 offices at GBP 165 per month. Calculate recurring monthly revenue only.","mrr",{"count_a":"37","price_a":"92","count_b":"14","price_b":"165"},"5714.00","GBP/month"),
("construction","India","Prefab railing ka exact contribution INR 1,375 per installed section hai aur monthly fixed expenditure 47,000. Whole sections break even?","break_even_contribution",{"contribution":"1375","fixed_cost":"47000"},35,"sections/month"),
("energy","Chile","A hypothetical rural cooling segment has 860 eligible sites, annual spend CLP 180000 each, serviceable share 40%, capture share 7.5% of reachable spend. Annual SOM?","som",{"buyers":"860","annual_spend":"180000","serviceable_pct":"40","capture_pct":"7.5"},"4644000.00","CLP/year"),
("media","Japan","A fictional exhibition audio licensing market has 125 eligible venues paying JPY 240,000 annually; 32% reachable. Estimate annual SAM.","sam",{"buyers":"125","annual_spend":"240000","serviceable_pct":"32"},"9600000.00","JPY/year"),
("waste_management","France","Assume 92 collection contracts each worth EUR 1,720 annually and all eligible. What is hypothetical annual TAM?","tam",{"buyers":"92","annual_spend":"1720"},"158240.00","EUR/year"),
("insurance","Ireland","A broker's SaaS admin product opens with 320 paying accounts. Exactly 24 of those accounts left this quarter. Ignore new additions; starting cohort churn?","churn",{"lost_customers":"24","starting_customers":"320"},"7.50","percent"),
("human_resources","Australia","A hiring workflow pilot retained 58 of the 64 starting paying employers at renewal; exclude new contracts. Cohort retention?","retention",{"retained_customers":"58","starting_customers":"64"},"90.63","percent"),
("construction","India","Site supplies inventory INR 3.25 lakh, trade receivables 1.80 lakh, trade payables 2.10 lakh. Operating working capital for these accounts?","working_capital",{"inventory":"325000","receivables":"180000","payables":"210000"},"295000.00","INR"),
("media","South Korea","A content production shop launches with KRW 8,200,000 cash, receives 3,450,000 settled this period, pays 4,100,000. Closing cash if no other flow?","closing_cash",{"opening_cash":"8200000","receipts":"3450000","payments":"4100000"},"7550000.00","KRW"),
("energy","Spain","A battery stockroom has EUR 238,000 annual cost of goods sold and EUR 34,000 mean inventory at cost. Inventory turns?","inventory_turns",{"annual_cogs":"238000","average_inventory":"34000"},"7.00","turns/year"),
("waste_management","India","Bulk collection rate INR 16,750 par confirmed discount 18% hai, additional fees nahi. Discounted invoice value?","discount",{"list_price":"16750","discount_pct":"18"},"13735.00","INR"),
("media","United States","A reporting tool's campaign costs USD 1,280 and attributable booked revenue USD 4,640 before refunds. Calculate revenue ROAS.","roas",{"attributed_revenue":"4640","ad_spend":"1280"},"3.63","ratio"),
("human_resources","India","एक प्रशिक्षण फर्म की मासिक नियमित सदस्यता आय 1,37,500 रुपये है; वृद्धि की धारणा बिना वार्षिकीकृत आय निकालें।","arr",{"mrr":"137500"},"1650000.00","INR/year"),
("insurance","United States","A hypothetical admin software product has ARPU USD 104 monthly, gross margin 75%, constant monthly customer churn 6%; approximate gross-margin LTV.","ltv",{"arpu":"104","gross_margin_pct":"75","churn_pct":"6"},"1300.00","USD/customer"),
("construction","Mexico","A prefabrication workshop previously shipped 44 lots at MXN 21,000, proposes 40 lots at MXN 25,000. Change in sales value, no cost inference?","revenue_delta",{"old_units":"44","old_price":"21000","new_units":"40","new_price":"25000"},"76000.00","MXN"),
]
TOOLS=[
("energy","India","Call financial_metrics for a maintenance team: units 42, price INR 6200, variable cost 2900, fixed cost 172000, cash 186000.","financial_metrics",{"units":42,"price":"6200","variable_cost":"2900","fixed_cost":"172000","cash":"186000"}),
("construction","United Kingdom","Use financial_metrics for a survey operation: units 9, price GBP 1450, variable cost 840, fixed cost 3900, cash 16500.","financial_metrics",{"units":9,"price":"1450","variable_cost":"840","fixed_cost":"3900","cash":"16500"}),
("media","France","Request market_size for a screening license: buyers 230, annual spend EUR 960, serviceable share 38%, capture 6%.","market_size",{"buyers":230,"annual_spend":"960","serviceable_pct":"38","capture_pct":"6"}),
("human_resources","India","Run market_size for a shift staffing software: buyers 780, annual spend INR 32500, serviceable share 27%, capture 4.5%.","market_size",{"buyers":780,"annual_spend":"32500","serviceable_pct":"27","capture_pct":"4.5"}),
("waste_management","United States","Call financial_metrics for a scrap collection route: units 18, price USD 310, variable cost 225, fixed cost 1800, cash 900.","financial_metrics",{"units":18,"price":"310","variable_cost":"225","fixed_cost":"1800","cash":"900"}),
("insurance","Germany","Use market_size for a fictional claims triage license: buyers 68, annual spend EUR 36000, serviceable share 50%, capture 12%.","market_size",{"buyers":68,"annual_spend":"36000","serviceable_pct":"50","capture_pct":"12"}),
]
DIALOGUES=[
("energy","India","Our approved solar service quote is for panel cleaning only.","Keep the quote limited to cleaning and published safety constraints.","Client just asked for rewiring at same rate; assume the earlier quote includes this?","No. Rewiring is a separate scope requiring verified technician authorization, site conditions, price and explicit approval."),
("construction","United Kingdom","We have 6 confirmed survey slots and can finish 2 per day.","Plan the current capacity with buffer for access delays.","Two slots are roof surveys that each take a whole day, so should the three-day plan stay?","Revise the schedule using the new workload: roof surveys consume two days, and the other four take at least two days at the original rate. Confirm access and buffer before committing."),
("waste_management","India","Humne dry waste collection ke liye 14 societies ki interest list banayi hai.","Interest ko signed service agreements se alag track karo.","Ab 5 societies contract sign kar chuki hain, baaki ne sirf call attend kiya.","Signed customers 5 report karo; baaki interested pipeline mein rakho. Collection capacity aur effective dates separately confirm karo."),
("media","Canada","Sponsor agreed to pay per published episode, not downloads.","Track episode acceptance and invoice terms.","New sponsor asked to pay for verified leads instead. Can we use old episode rate as lead price?","No. Confirm the new lead definition, price, attribution and consent before modelling revenue. Preserve the old contract separately."),
("human_resources","France","The current manpower contract includes weekday daytime coverage.","Track staffing by the contracted shifts.","A client wants holiday coverage added but says all other terms unchanged.","Verify separate availability, pay and holiday terms before accepting. Keep the old quote as an earlier version until the new scope is approved."),
("insurance","India","ग्राहक ने नए बीमा आवेदन की रसीद भेजी है।","आवेदन की रसीद को सक्रिय पॉलिसी न मानें।","अब ग्राहक ने ईमेल दिखाया जिसमें अतिरिक्त दस्तावेज मांगे गये हैं।","स्थिति दस्तावेज लंबित है। स्वीकृति और प्रभावी तारीख मिलने तक कवरेज सक्रिय होने का दावा न करें।"),
("education","Brazil","A training provider bills only completed lab sessions.","Separate scheduled and completed sessions.","The lab closed unexpectedly and learners got vouchers; can the vouchers count as completed sessions?","No. Record vouchers as rescheduled or credited obligations and recognize completed delivery only when it occurs under the contract."),
("logistics","Japan","Cold storage quote is conditional on verified temperature logging at handover.","Keep pickup acceptance conditional on the required records.","The sensor failed but the customer says the shipment is likely fine.","Do not record a verified temperature or accept outside agreed conditions. Follow authorized exception handling and obtain reliable records."),
]
def build_batches():
    generic=[]
    for i,line in enumerate(x for x in (HERE/"cases.txt").read_text().splitlines() if x and not x.startswith("#")):
        c,ind,reg,lang,kind,q,a=line.split("|",6)
        generic.append(row(f"D-S{i+1:03}",c,ind,reg,q,a,lang=lang,kind=kind,difficulty="advanced"))
    nums=[]
    for i,(ind,reg,q,m,x,e,u) in enumerate(NUM,1):
        lang="hi" if any("\u0900"<=c<="\u097f" for c in q) else "hinglish" if " ka " in q or " par " in q else "en"
        nums.append(numeric(f"D-N{i:03}",ind,reg,q,m,x,e,u,category="market_sizing" if m in {"tam","sam","som"} else "financial",lang=lang,basis="Conditional on supplied values; no observed market claim."))
    tools=[tool(f"D-T{i+1:03}",*v) for i,v in enumerate(TOOLS)]
    dialogs=[row(f"D-V{i+1:03}","conversation",ind,reg,q,a,kind="conversation",lang="hi" if any("\u0900"<=c<="\u097f" for c in q) else "hinglish" if "Humne" in q else "en",extra=[("assistant",a0),("user",q1)],difficulty="advanced") for i,(ind,reg,q,a0,q1,a) in enumerate(DIALOGUES)]
    result={"sector_decisions":generic,"numeric":nums,"tools":tools,"dialogues":dialogs}
    for rows in result.values():
        for r in rows:validate(r)
    return result
