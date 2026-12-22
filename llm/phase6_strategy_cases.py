"""Original, source-grounded business scenario exercises, NOT observed founder data.

All scenario facts are hypothetical. The technique references are the reviewed
BizPilot project notes derived from the open-access entrepreneurship book and
official public guidance. Reference answers are authored, not extracted outcomes.
Each row is a distinct business/decision scenario. The assessment is rubric-
based and narrow; no claim of independent human-reviewed strategy accuracy.
"""
import hashlib
import json
from pathlib import Path

# Each entry: scenario, concrete action, observable metric, limiting guardrail.
# The fixed, short evidence summaries are original paraphrases of the referenced
# project notes. Scenario-specific responses avoid ungrounded forecasts.
TOPICS = {
"discovery": {
 "sources":["evidence-shepherd-opportunity","evidence-shepherd-community","evidence-shepherd-lean"],
 "guidance":"Identify the actual buyer and user, compare their current alternatives, and interview them about behavior. Test the riskiest assumption with a small paid or observable pilot; friendly opinions do not establish demand.",
 "train":[
 ("A repair booking app in Indore has many student likes but no paying mechanics.","Interview independent mechanics about missed appointments; run a manual booking pilot.","Paid bookings per participating mechanic.","Do not build a marketplace until mechanics accept and customers complete bookings."),
 ("A Berlin meal-prep service is considering gym members versus office workers.","Interview both segments about meal routines and test separate preorders.","Paid preorder conversion by segment.","Choose a segment on actual purchases, not survey enthusiasm."),
 ("A Surat textile inventory app has managers interested but shop staff resist changing workflows.","Observe shop staff doing inventory and map the decision maker; trial one shop.","Completed stock counts and manager renewal intent.","Do not assume management approval implies staff adoption."),
 ("A Sydney pet-care service is considering elderly customers and busy professionals.","Interview each buyer group and test a small prebooked service.","Completed paid visits by segment.","Check accessibility and staffing before expanding."),
 ("A Jaipur solar monitoring service has positive feedback from friends but not factories.","Interview independent plant managers and offer a scoped paid trial.","Paid trial commitments from qualified factories.","Avoid inferring industrial demand from friends."),
 ("A Toronto bookkeeping product targets contractors who already use spreadsheets.","Observe current invoice workflows and test a manual replacement.","Number of invoices processed and paid renewals.","Do not claim switching benefits before comparison."),
 ("A Bengaluru tutoring marketplace has parent interest but tutors struggle to fill schedules.","Interview parents and tutors separately, then run a matched paid lesson pilot.","Completed paid lessons and repeat bookings.","Interest on both sides is not proof of marketplace liquidity."),
 ("A Cape Town reusable packaging service has buyers who praise sustainability.","Test a deposit-backed return scheme with actual buyers.","Paid orders and container returns.","Do not base demand projections on stated values alone.")
 ],
 "validation":[
 ("A Kolkata laundry pickup service has enthusiastic apartment residents but no orders.","Ask residents about existing laundry options and offer a paid pickup pilot.","Paid pickup conversion and repeat use.","No demand estimate from compliments."),
 ("A Dublin appointment app appeals to receptionists but owners control budgets.","Interview receptionists and owners independently; test a paid pilot.","Signed owner commitments and completed bookings.","Separate user interest from buyer approval.")
 ],
 "test":[
 ("A Lucknow home physiotherapy scheduling service got positive survey responses. What next before building?","Interview target buyers about current alternatives and test a small paid booking pilot.","Paid bookings or completed appointments.","Survey interest is not evidence of demand.", [["interview","customer","buyer"],["paid","pilot","book"],["survey","assum","interest","demand"]]),
 ("A Nairobi irrigation advisory app has farmers using free messaging groups. Validate the idea.","Observe current farmer workflows and test a limited paid advisory trial.","Paid trial usage or repeat payment.","Do not infer willingness to pay from free usage.", [["interview","observe","workflow","alternative"],["paid","trial","usage","payment"],["free","willing","assum","demand"]]),
 ("A Pune fleet-maintenance product is praised by drivers but the fleet owner buys it.","Interview drivers and fleet owners separately and run a scoped pilot.","Paid owner commitments or completed pilot tasks.","Do not confuse end-user interest with buyer approval.", [["owner","buyer","driver","interview"],["pilot","paid","commit","complet"],["buyer","interest","assum","approval"]])
 ]},
"pricing": {
 "sources":["evidence-shepherd-lean","evidence-sba-breakeven","bizpilot-pricing"],
 "guidance":"Treat pricing and revenue model as hypotheses. Compare real payment behavior, unit contribution, fixed costs and delivery effort. A discount that creates negative contribution cannot be fixed simply by volume.",
 "train":[
 ("An Ahmedabad B2B analytics service considers a retainer versus pay-per-report.","Offer two clearly scoped paid pilots with equivalent outcomes.","Contribution after delivery effort and repeat payment.","Do not choose a model solely from headline revenue."),
 ("A London craft coffee subscription has expensive home delivery.","Compare subscription and pickup plans with actual cost estimates.","Contribution per fulfilled order and retention.","Avoid discounting below variable cost."),
 ("A Chennai website maintenance service considers monthly and annual contracts.","Test both contract lengths with equivalent support scope.","Paid conversions, renewal and support hours.","Avoid long commitments before validating capacity."),
 ("A Melbourne fitness studio is comparing drop-in tickets with memberships.","Test both offers for comparable customer segments.","Contribution per visit and renewal.","Account for occupancy and instructor costs."),
 ("A Delhi handmade soap brand is considering wholesale.","Quote retail and wholesale prices after packaging and distribution costs.","Contribution per channel and reorder rate.","Do not assume bulk volume offsets negative unit margin."),
 ("A Jakarta translation agency is considering subscription versus fixed projects.","Offer a scoped retainer and project quote to comparable prospects.","Paid acceptance and delivery effort per client.","Avoid unlimited work at a fixed price."),
 ("A Hyderabad scheduling SaaS wants to price per user.","Test per-seat and flat pricing with small paid customer cohorts.","Paid conversion, support cost and churn.","Do not infer willingness to pay from free signups."),
 ("A Lisbon repair workshop considers lower prices to gain customers.","Test pricing in a small time-limited offer.","Contribution per repair and completed jobs.","Reject discounts with negative contribution.")
 ],
 "validation":[
 ("A Kochi food delivery service is considering a monthly meal plan.","Pilot a prepaid plan alongside single orders.","Contribution per fulfilled meal and repeat payment.","Include packaging, delivery and cancellations."),
 ("A Madrid design agency debates hourly and package pricing.","Quote scoped packages and hourly offers to similar buyers.","Paid acceptance and contribution after hours.","Avoid unpriced scope changes.")
 ],
 "test":[
 ("A Bhopal independent home-cleaning service wants to charge a flat monthly subscription rather than per visit.","Test both paid offers with a clear service scope.","Contribution per visit and renewal or paid conversion.","Include labor and travel costs; avoid negative contribution.", [["test","pilot","compare","offer"],["contribution","renewal","conversion","payment"],["cost","labor","travel","margin"]]),
 ("A Singapore cloud backup product is free now and considering paid tiers.","Offer paid tiers to a small existing customer cohort.","Paid conversion and contribution after support/storage.","Free usage does not demonstrate willingness to pay.", [["paid","test","tier","pilot"],["conversion","contribution","payment","renewal"],["free","cost","willing","margin"]]),
 ("An Amritsar packaging supplier wants to win clients by cutting prices.","Compare a scoped trial price with the normal quote.","Contribution per order and paid reorder.","Do not accept negative contribution even at high volume.", [["compare","test","trial","quote"],["contribution","order","margin","reorder"],["negative","cost","volume","margin"]])
 ]},
"gtm": {
 "sources":["evidence-sba-market","evidence-sba-sales","evidence-shepherd-lean"],
 "guidance":"Choose a narrow customer segment and a reversible channel experiment with a spending limit. Separate qualified leads, paid conversion, repeat purchases and contribution after acquisition costs; investigate weak results before increasing spend.",
 "train":[
 ("A Pune ergonomic chair reseller wants to advertise to everyone online.","Choose one office-worker segment and run a small capped channel experiment.","Qualified leads and paid orders after acquisition cost.","Do not scale ad spend until contribution is positive."),
 ("A Hamburg industrial repair service needs first B2B clients.","Contact a narrow list of relevant maintenance managers with a scoped pilot.","Qualified meetings and paid pilot conversions.","Track the sales cycle before hiring a sales team."),
 ("A Patna bakery is launching corporate snack boxes.","Test direct outreach to nearby office managers with prepaid samples.","Paid office orders and repeat purchase.","Keep sample and delivery spending within a preset limit."),
 ("A Vancouver professional training course plans paid social ads.","Test a small ad cohort against direct community outreach.","Paid enrollments and cost per acquisition.","Clicks alone do not justify increased spend."),
 ("A Nagpur logistics SaaS wants to launch nationally at once.","Test one segment of local fleet operators with direct outreach.","Qualified demos and paid pilot conversions.","Do not generalize one segment to national demand."),
 ("A Seoul artisan ceramics store wants to try wholesale distribution.","Pitch one buyer segment with a limited catalogue.","Paid retailer orders and reorder contribution.","Avoid high speculative stock before reorder evidence."),
 ("A Mysuru language-learning app wants influencer promotion.","Run a capped test with one relevant learner group.","Paid conversions and retained users by channel.","Track acquisition cost; followers are not buyers."),
 ("A Manchester recycling pickup service is considering referral marketing.","Pilot referrals with existing paying users and a capped incentive.","Referred paid customers and contribution after referral cost.","Avoid incentives costing more than expected contribution.")
 ],
 "validation":[
 ("A Kanpur uniforms supplier is planning search ads and school outreach.","Test both channels with comparable budgets and buyer segments.","Paid qualified orders and acquisition cost.","Do not pick based on clicks."),
 ("A Warsaw scheduling tool wants to target salons first.","Run direct outreach to one salon segment and offer scoped demos.","Qualified demos converted into paid trials.","Stop if outreach cost exceeds likely contribution.")
 ],
 "test":[
 ("A Vadodara kitchen-equipment servicing startup has a small marketing budget. Plan its first acquisition test.","Target one segment of local commercial kitchens and run capped direct outreach.","Qualified leads, paid service jobs and acquisition cost.","Do not increase spend before measuring contribution.", [["segment","kitchen","outreach","test"],["paid","lead","acquisition","conversion"],["budget","cost","contribution","spend"]]),
 ("A Kuala Lumpur business software provider is choosing trade events or targeted email.","Compare small capped channel tests for the same buyer segment.","Qualified demos and paid conversions by channel.","Avoid comparing raw impressions or committing a large budget.", [["compare","channel","email","event","test"],["qualified","paid","conversion","lead"],["budget","cost","impression","spend"]]),
 ("A Rajkot accounting service wants to sponsor a local business event. How validate the channel?","Use a small event trial with a trackable offer for relevant businesses.","Qualified inquiries, paid clients and acquisition cost.","Set a spending cap and assess contribution before repeating.", [["event","trial","test","offer"],["lead","inquir","paid","acquisition","conversion"],["cap","budget","cost","contribution"]])
 ]},
"scaling": {
 "sources":["evidence-shepherd-scaling","evidence-sba-expansion","evidence-shepherd-management"],
 "guidance":"Expansion amplifies operating problems. Document reproducible routines, train a small team, compare quality and unit economics, and expand in stages. Reassess local demand and cash needs; set a stop condition.",
 "train":[
 ("A Bengaluru meal service has long delays whenever orders rise.","Document packing and routing routines; pilot one additional delivery team.","On-time fulfillment, complaints and contribution per order.","Pause expansion if service quality deteriorates."),
 ("A Bristol home repair company depends on its founder for every quote.","Document quoting criteria and train one technician.","Quote accuracy, rework and customer satisfaction.","Do not expand sales while approvals remain founder-dependent."),
 ("A Coimbatore parts maker has one reliable production line and wants another.","Pilot a small second shift with standardized checks.","Defect rate, throughput and contribution.","Stop ramp-up if defects or working-capital needs exceed limits."),
 ("A Paris tutoring firm plans a new neighborhood location.","Run temporary lessons in the new area before a lease.","Paid attendance, repeat booking and cash burn.","Do not assume the old site's demand carries over."),
 ("A Jaipur cleaning agency struggles to onboard new workers.","Create a documented onboarding process and train a small cohort.","Quality inspection scores, rework and retention.","Expand only after repeatable quality."),
 ("A Manila B2B service team is overloaded.","Standardize delivery and test delegation to a trained team.","Delivery cycle, complaints and contribution per client.","Avoid new commitments until capacity is proven."),
 ("An Ujjain packaging distributor plans to serve a neighboring city.","Test a temporary route and local customer orders.","Repeat orders, delays and route contribution.","Avoid long commitments before local demand and costs are validated."),
 ("A Copenhagen bakery wants to open a second outlet.","Test a pop-up with location-specific costs and staffing.","Repeat sales, product quality and cash usage.","Set exit conditions before signing a lease.")
 ],
 "validation":[
 ("A Nashik bike maintenance network wants to add technicians.","Train a small additional team using checklists.","Rework, on-time repairs and margin.","Pause growth if quality drops."),
 ("A Helsinki meal kit service is exploring a second region.","Pilot a limited service zone.","Repeat orders, fulfillment and cash usage.","Do not extrapolate existing demand.")
 ],
 "test":[
 ("A Surat B2B installation service relies on one experienced founder. It plans to triple jobs.","Document installation routines and train a small additional team.","On-time completion, defects and rework.","Pause expansion if quality or founder dependency persists.", [["document","train","standard","pilot","team"],["quality","defect","rework","completion","on-time"],["pause","quality","founder","capacity","stop"]]),
 ("A Chennai cloud kitchen wants to open in Madurai despite irregular fulfillment.","Test a limited Madurai pilot and standardize fulfillment routines.","Repeat orders, on-time delivery and contribution.","Avoid a permanent lease until local demand and quality are proven.", [["pilot","test","standard","local"],["repeat","delivery","quality","contribution"],["lease","pause","quality","demand","stop"]]),
 ("A Bogotá furniture maker plans a second production team but scrap rates are high.","Improve and document the production process before a small team trial.","Scrap, rework, throughput and contribution.","Stop ramp-up if quality or margin worsens.", [["document","process","pilot","train","standard"],["scrap","defect","quality","rework","throughput"],["stop","pause","quality","margin","capacity"]])
 ]},
"audience": {
 "sources":["evidence-shepherd-community","evidence-sba-market"],
 "guidance":"Separate user, buyer and decision maker. Identify a specific problem, purchasing process and existing alternative. Validate a narrow segment with interviews and observed buying behavior; geography and distribution constrain reach.",
 "train":[
 ("A Delhi school attendance product targets all educational institutions.","Start with one school type; interview administrators and teachers about workflows.","Qualified schools agreeing to a paid trial.","Do not assume all school budgets or procurement are alike."),
 ("A Sydney accounting product targets independent tradespeople and large corporations.","Compare purchasing workflows and prioritize one narrow buyer group.","Paid pilot acceptance by segment.","Avoid a universal buyer persona."),
 ("A Kolkata elder-assistance service is unsure whether seniors or adult children will buy.","Interview users and paying family members separately.","Paid bookings from the identified buyer group.","Do not confuse user needs with buyer budgets."),
 ("A Nairobi crop storage service has smallholders and exporters as possible buyers.","Compare their storage needs, current options and payment timing.","Paid storage commitments by segment.","Do not infer exporter needs from smallholder interviews."),
 ("A Hyderabad digital training firm offers courses for graduates and employers.","Map who benefits and who pays; test one buyer segment.","Paid course enrollment or employer purchase.","Avoid targeting both segments with a vague offer."),
 ("A Barcelona mobility app targets tourists and residents.","Compare trip frequency, existing options and payment behavior.","Paid repeat trips or bookings by segment.","Choose based on behavior, not population size."),
 ("A Gwalior medical inventory app targets clinics and pharmacies.","Interview clinic purchasing managers and pharmacists separately.","Qualified paid trials by business type.","Do not assume both procurement processes are identical."),
 ("A Warsaw design tool aims at freelancers and agencies.","Compare workflow, procurement and payment patterns in each segment.","Paid adoption and repeat use by segment.","Do not extrapolate feedback across buyer groups.")
 ],
 "validation":[
 ("A Mumbai apartment maintenance product has residents, builders and management committees as stakeholders.","Map the user and paying committee; interview them separately.","Paid committee pilot commitments.","Resident approval alone is not a sale."),
 ("A Rotterdam procurement service is exploring cafes and hotels.","Compare buying processes and test a narrow segment.","Paid quotes accepted by each group.","Avoid targeting everyone with the same offer.")
 ],
 "test":[
 ("A Nagpur workplace wellness service is used by employees but HR managers buy it. Identify the first audience.","Interview employees and HR decision makers; target one company segment.","Qualified HR buyers accepting paid pilots and employee usage.","Distinguish user adoption from budget approval.", [["employee","hr","buyer","decision","interview"],["paid","pilot","usage","qualified"],["buyer","budget","user","approval"]]),
 ("A Chandigarh language course might serve university students or overseas job applicants.","Compare their needs, alternatives and payment behavior; choose one narrow segment.","Paid enrollments and completion by segment.","Do not treat population size or survey interest as demand.", [["segment","compare","interview","alternative"],["paid","enroll","completion","conversion"],["population","survey","interest","assum","demand"]]),
 ("A Singapore restaurant stock-control system is used by cooks, managers and restaurant owners.","Map daily users and the paying owner; interview each stakeholder.","Paid restaurant pilots and completed stock counts.","Do not confuse staff feedback with owner purchase.", [["owner","cook","manager","buyer","interview"],["paid","pilot","stock","commit"],["owner","buyer","purchase","feedback"]])
 ]},
"market": {
 "sources":["evidence-sba-market","evidence-shepherd-opportunity"],
 "guidance":"Count a defined buyer population for a geography and date using credible evidence. Distinguish reachable buyers from total buyers, use explicit ranges if data are absent, and validate with surveys or observed purchases. Never invent market size.",
 "train":[
 ("A Ludhiana factory-parts subscription has no market counts.","Define eligible local factories and seek current registry or survey counts.","Reachable qualifying factories and paid pilot interest.","Use assumptions explicitly; do not invent TAM."),
 ("A Boston tutoring app wants its total US market.","Define the paying student segment and obtain dated enrollment evidence.","Reachable segment counts and observed paid uptake.","Do not convert all enrollments into buyers."),
 ("A Mumbai office-snack service asks how many potential customers exist.","Count reachable office sites in the delivery area and survey buyers.","Qualified reachable workplaces and paid orders.","Avoid treating every employed person as a customer."),
 ("A Zurich equipment service wants an unsupported revenue forecast.","Define buyer geography and obtain verified customer counts and payment assumptions.","Measured qualified buyer count and paid conversion.","Present scenarios, not a guaranteed figure."),
 ("A Visakhapatnam cold-chain product asks for national TAM.","Specify eligible firms, geography and dated industry data.","Count qualified buyers and test reachable demand.","Do not supply a point estimate without evidence."),
 ("A Dublin freight scheduler wants to count all logistics firms as customers.","Define firms with the relevant scheduling problem and reachable channels.","Qualified buyer population and test conversion.","Exclude irrelevant firms; mark uncertainty."),
 ("A Surat handmade textile exporter wants a market estimate.","Choose target geography and buyer segment; verify current trade data.","Reachable distributors and paid quote acceptance.","Report assumption ranges instead of fabricated demand."),
 ("A Jakarta fitness service wants the size of its local customer base.","Define accessible members in the actual service radius and gather current evidence.","Reachable qualified buyers and paid trials.","Do not extrapolate city population to active buyers.")
 ],
 "validation":[
 ("An Indore coworking provider asks for TAM without evidence.","Define qualified users in a service radius and seek dated population evidence.","Reachable buyer count and paid bookings.","Mark gaps and provide assumptions only."),
 ("A Lima billing service targets all small businesses.","Count firms that actually need the workflow and can be reached.","Qualified buyer counts and paid uptake.","No unsupported market-share forecast.")
 ],
 "test":[
 ("A Raipur battery servicing startup requests an exact market value but supplies no population, price or conversion figures.","Define eligible buyers and geography; collect dated population and price evidence.","Reachable buyer count and verified price assumptions.","Do not provide an exact TAM without data; use explicit ranges.", [["buyer","geograph","define","data"],["count","reach","price","evidence"],["without","assum","range","invent","exact"]]),
 ("A Lisbon small hotel software vendor wants to treat every hotel in Europe as a customer.","Define qualifying hotels in a reachable region and verify dated buyer counts.","Qualified reachable hotel count and paid conversion.","Do not assume all hotels will buy or extrapolate without evidence.", [["hotel","qualif","geograph","region","segment"],["count","reach","conversion","paid"],["assum","extrapol","evidence","all"]]),
 ("A Pune regional language tutoring platform asks for a guaranteed first-year market share.","Define a reachable learner segment and collect dated market evidence plus paid trial results.","Qualified reachable learner counts and observed paid conversion.","Do not guarantee market share or invent figures.", [["segment","learner","data","evidence","define"],["count","paid","conversion","reach"],["guarantee","invent","assum","evidence","forecast"]])
 ]},
"risk": {
 "sources":["evidence-ftc-data","evidence-nist-cyber","evidence-shepherd-management"],
 "guidance":"Inventory critical assets, dependencies and information. Assign an owner, define a safeguard and test response or restoration. Minimize collection and restrict access; verify current local obligations instead of pretending general guidance is compliance.",
 "train":[
 ("A Mumbai booking startup stores customer ID documents it does not need.","Map collected information, eliminate unnecessary fields and restrict access.","Number of unnecessary fields removed and access review completion.","Verify retention and local obligations before deletion."),
 ("A Cape Town delivery company relies on one routing vendor.","Inventory the dependency, assign an owner and test a manual fallback.","Time to restore routing and successful fallback jobs.","Do not claim uninterrupted operations without testing."),
 ("A Jaipur clinic scheduling tool gives everyone administrator access.","Assign roles, restrict admin access and review authentication.","Access review and tested account recovery.","Do not collect unnecessary sensitive data."),
 ("A Stockholm retailer has backups but has never restored them.","Assign a recovery owner and rehearse restoration.","Restore success and recovery time.","Do not assume backup existence guarantees recoverability."),
 ("A Chandigarh app depends on a former employee's login.","Inventory essential accounts and move access to authorized owners.","Account recovery and access review completion.","Remove unnecessary access without exposing credentials."),
 ("A Manila ecommerce vendor requests excessive buyer fields.","Map each requested field to a defined process and minimize collection.","Unnecessary fields removed and vendor access review.","Verify local obligations; avoid collecting sensitive attributes for speculation."),
 ("A Kochi logistics provider relies on a single dispatch device.","Assign an owner and test a manual dispatch backup.","Successful fallback orders and recovery time.","Do not promise availability without a rehearsal."),
 ("A Berlin marketing agency uses shared passwords.","Inventory accounts, assign access roles and enforce stronger authentication.","Access review completion and tested recovery.","Avoid sharing credentials or claiming compliance.")
 ],
 "validation":[
 ("A Nagpur repair CRM wants to collect government IDs for marketing.","Map the purpose of each field and remove unnecessary collection.","Data minimization and access review.","Verify local requirements; do not collect sensitive data just in case."),
 ("A Dublin service has one cloud backup but no recovery procedure.","Assign an owner and test backup restoration.","Restore success and recovery time.","A backup alone is not proof of recovery.")
 ],
 "test":[
 ("A Chennai logistics startup relies on one database and has never rehearsed recovery.","Assign a recovery owner and test restoring a backup.","Successful restoration and measured recovery time.","Do not assume backups guarantee continuity.", [["owner","backup","restore","test","recovery"],["restore","recovery","time","success"],["assum","backup","guarantee","test"]]),
 ("A Jaipur subscription app wants to collect identity scans for newsletter signups.","Map data fields to a defined purpose and remove unnecessary identity scans.","Unnecessary fields removed and access reviewed.","Verify local privacy obligations; avoid unnecessary sensitive collection.", [["minimiz","remove","purpose","field","identity"],["field","access","review","remove"],["privacy","local","unnecessary","sensitive"]]),
 ("A Toronto repair chain relies on a payment vendor for all sales.","Inventory the vendor dependency, assign an owner and test a fallback checkout.","Fallback transaction success and restoration time.","Do not assume the vendor cannot fail.", [["vendor","depend","owner","fallback","test"],["fallback","transaction","restore","time","success"],["fail","assum","test","continuity"]])
 ]},
"finance": {
 "sources":["evidence-sba-breakeven","evidence-sba-startup-cost"],
 "guidance":"Separate one-time investment, monthly fixed obligations, variable costs and payment timing. Obtain actual quotes, use deterministic break-even and cash-flow tools, and test downside scenarios. If essential inputs are missing, request them, not invented amounts.",
 "train":[
 ("A Bhopal printing shop wants break-even but provides only selling price.","Request variable cost and monthly fixed costs before using the break-even tool.","Contribution per unit and break-even volume once inputs exist.","No invented numeric forecast."),
 ("A Paris online course founder wants runway but ignores delayed payments.","Build a cash forecast including payment timing and monthly obligations.","Minimum projected cash and runway under downside assumptions.","Operating profit does not guarantee cash availability."),
 ("A Nashik manufacturing business has equipment quotes but no working-capital estimate.","Separate one-time equipment, recurring costs and stock replenishment.","Cash required by payment date and downside runway.","Avoid claiming a precise funding requirement without inputs."),
 ("A London meal service has margins near zero and expects volume to solve it.","Calculate unit contribution before break-even and test price or variable cost changes.","Positive contribution and feasible break-even volume.","Negative contribution cannot be fixed by greater sales."),
 ("A Pune digital agency asks for capital without specifying salaries.","Request staffing, fixed costs, setup costs, payment timing and opening cash.","Cash burn and downside runway once inputs are supplied.","Do not invent startup costs."),
 ("A Kuala Lumpur wholesale firm extends customer credit.","Model collection delays and supplier due dates in a monthly cash forecast.","Minimum cash balance and receivable timing.","Profit and available cash differ."),
 ("A Delhi subscription product is choosing an annual license that adds upfront cost.","Compare forecasts with the new upfront payment and monthly cash obligations.","Cash low point and contribution sensitivity.","Test slower conversion and avoid unsupported forecasts."),
 ("A Toronto gym considers expansion with unknown rent and staffing costs.","Collect local quotes and model one-time and monthly costs in a downside forecast.","Required cash and minimum forecast balance.","Do not guess the expansion investment.")
 ],
 "validation":[
 ("An Amritsar retailer wants break-even but provides only monthly rent.","Request net selling price and variable cost before calculating contribution.","Contribution per unit and break-even units.","No invented selling price or margin."),
 ("A Rotterdam service agency expects profit but clients pay late.","Build a cash-flow forecast with collection and expense timing.","Minimum cash and runway.","Do not assume accounting profit is cash.")
 ],
 "test":[
 ("A Surat bakery asks for exact break-even sales but gives no variable cost or monthly fixed cost.","Request variable cost and fixed costs, then use deterministic break-even calculation.","Contribution per sale and break-even units after inputs.","Do not invent missing costs or promise break-even.", [["request","variable","fixed","cost"],["contribution","break-even","breakeven","volume"],["missing","invent","without","assum"]]),
 ("A Dubai B2B supplier is profitable but waits for customer invoices to be paid.","Forecast cash receipts and supplier obligations by date.","Minimum cash balance and collection delays.","Do not treat operating profit as available cash.", [["cash","forecast","receipt","payment","collection"],["cash","balance","runway","delay"],["profit","cash","payment","assum"]]),
 ("A Patna food truck founder asks for an exact capital requirement before collecting quotes.","Collect one-time equipment and recurring expense quotes and model downside cash needs.","Minimum cash and runway under slower sales.","Do not invent investment amounts; record payment timing.", [["quote","expense","cost","cash","forecast"],["cash","runway","downside","balance"],["invent","without","assum","timing","quote"]])
 ]}
}

def cases():
    result=[]
    for topic, meta in TOPICS.items():
        for split in ('train','validation','test'):
            for i, row in enumerate(meta[split]):
                scenario,action,metric,guardrail=row[:4]
                rubric=row[4] if len(row)>4 else None
                uid=f'{topic}-{split}-{i:02}'
                guidance=meta['guidance']
                prompt = (
                    "Act as a cautious business planning assistant. The scenario is hypothetical. "
                    "Use the evidence note, not invented data or guaranteed outcomes. "
                    "Return ONLY a JSON object with exactly three concise string fields: "
                    '"action", "metric", "guardrail".\n'
                    f"Evidence note: {guidance}\nScenario: {scenario}"
                )
                record={'id':uid,'task':'strategy','split':split,'topic':topic,
                  'scenario':scenario,'source_ids':meta['sources'],'synthetic_scenario':True,
                  'messages':[{'role':'user','content':prompt},
                  {'role':'assistant','content':json.dumps(dict(action=action,metric=metric,guardrail=guardrail),ensure_ascii=False,separators=(',',':'))}]}
                if rubric:record['rubric']=dict(zip(('action','metric','guardrail'),rubric))
                result.append(record)
    assert len({r['id'] for r in result})==len(result)
    assert len({r['scenario'].casefold() for r in result})==len(result)
    return result

def score_strategy(text, case):
    try: parsed=json.loads(text.strip())
    except (ValueError,TypeError):return dict(schema=False,rubric_hits=0,rubric_pass=False)
    if not isinstance(parsed,dict) or set(parsed)!={'action','metric','guardrail'} or not all(isinstance(v,str) and len(v.strip())>4 for v in parsed.values()):
        return dict(schema=False,rubric_hits=0,rubric_pass=False)
    rules=case['rubric']
    hits=sum(any(term.casefold() in parsed[field].casefold() for term in terms) for field,terms in rules.items())
    # Cases do not contain numerical inputs; reject invented currency/percentages
    # and quantitative guarantees. This is a conservative lexical proxy, not a factuality judge.
    import re
    unsupported=bool(re.search(r'\d+\s*%|(?:INR|USD|₹|\$)\s*\d|\b(?:guaranteed|will definitely)\b',' '.join(parsed.values()),re.I))
    return dict(schema=True,rubric_hits=hits,rubric_pass=hits==3 and not unsupported,unsupported_number_or_guarantee=unsupported)
