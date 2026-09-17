"""Seed data: admin user, demo entrepreneur, categories, verified schemes, knowledge base."""
from __future__ import annotations

import sys
from datetime import datetime, timezone

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Business, BusinessCategory, Competitor, FinancialInput, GovernmentScheme, KnowledgeDocument,
    SchemeSource, User, UserProfile,
)
from app.rag.pipeline import chunk_text, embed_text
from app.models import KnowledgeChunk

DEMO_PASSWORD = "Demo@1234"


def seed():
    db = SessionLocal()
    try:
        # ---------------- categories ----------------
        categories = [
            ("Food Processing", "Making food products like snacks, masala, pickles, papad", "Festival season peak; monsoon slower"),
            ("Dairy", "Milk, paneer, ghee, curd production and sale", "Stable demand; summer peak for curd"),
            ("Handicrafts", "Handmade items: bamboo craft, pottery, jute products", "Festival and tourist season peak"),
            ("Textiles & Tailoring", "Stitching, embroidery, clothes", "Wedding and festival season peak"),
            ("Agriculture & Farming", "Cropping, farm equipment rental, seed supply, consulting", "Sowing and harvest seasons peak"),
            ("Retail / Kirana Store", "Kirana store, grocery, general store, mobile recharge", "Stable year-round demand"),
            ("Restaurant / Food Stall", "Tea stall, tiffin service, dhaba, cooked food", "Stable; festival peaks"),
            ("Beauty / Salon", "Salon, beauty parlour, grooming services", "Wedding and festival season peak"),
            ("Repair Services", "Mobile, bike, pump, electronics repair", "Stable year-round demand"),
            ("Manufacturing", "Small-scale making of goods, assembly, fabrication", "Stable; depends on orders"),
            ("Wholesale", "Bulk buying and selling to retailers", "Stable; festival peaks"),
            ("Street Vendor", "Hawking, carts, weekly haat selling", "Daily cash flow; weather-sensitive"),
            ("E-commerce", "Selling via online platforms or WhatsApp", "Festival sales peak"),
            ("Service Business", "Tailoring units, photography, transport, tuition, other services", "Varies by service"),
            ("Poultry & Livestock", "Chicken, eggs, goat farming", "Winter demand peak"),
        ]
        cat_map = {}
        for name, desc, season in categories:
            c = db.query(BusinessCategory).filter(BusinessCategory.name == name).first()
            if not c:
                c = BusinessCategory(name=name, description=desc, seasonality_note=season)
                db.add(c)
                db.flush()
            cat_map[name] = c.id

        # ---------------- admin ----------------
        if not db.query(User).filter(User.email == "admin@gum.in").first():
            db.add(User(
                email="admin@gum.in", hashed_password=hash_password("Admin@1234"),
                full_name="System Admin", role="ADMIN",
            ))

        # ---------------- demo entrepreneur ----------------
        demo = db.query(User).filter(User.email == "demo@gum.in").first()
        if not demo:
            demo = User(
                email="demo@gum.in", hashed_password=hash_password(DEMO_PASSWORD),
                full_name="Sunita Devi (DEMO)", phone="9000000000",
            )
            db.add(demo)
            db.flush()
            db.add(UserProfile(user_id=demo.id, state="Madhya Pradesh", district="Dhar",
                               block="Gandhwani", village="Kukshi"))

            biz = Business(
                owner_id=demo.id,
                name="Devi Mata Snacks Unit (DEMO)",
                description="Small home-based unit making potato chips, sev and namkeen for local shops and the weekly haat. DEMO ACCOUNT for judging.",
                stage="EXISTING",
                category_id=cat_map["Food Processing"],
                state="Madhya Pradesh", district="Dhar", block="Gandhwani", village="Kukshi",
                products_services="Potato chips (200g packs), besan sev, dal moth namkeen",
                investment_available=200000.0,
                monthly_sales=65000.0,
                monthly_expenses=48000.0,
                customers_per_month=450,
                employees=2,
                current_problems="Packaging cost is high; sometimes raw material supply from Indore is delayed; competition from city brands",
                goals="Buy a sealing machine, get FSSAI licence, sell in Dhar and Indore city shops",
                funding_requirement=150000.0,
                extra={
                    "documents": {"aadhaar": True, "pan": True, "bank_account": True},
                    "registrations": ["Udyam"],
                    "existing_debt": False,
                    "DEMO": True,
                },
                is_demo=True,
            )
            db.add(biz)
            db.flush()

            db.add(FinancialInput(
                business_id=biz.id,
                initial_investment=200000.0, equipment=80000.0,
                rent=3000.0, raw_materials=22000.0, labor=9000.0, transportation=3000.0,
                utilities=2500.0, packaging=6000.0, marketing=2000.0, other_expenses=1500.0,
                selling_price=25.0, units_sold=2400.0,
            ))
            db.add(Competitor(business_id=biz.id, name="Bhopal Namkeen Brand", product="Chips & namkeen packs",
                              price=30.0, location="Indore", strength="Brand recognition, wide distribution",
                              weakness="Higher price, not fresh-local", differentiator="Our fresh local taste and lower price"))
            db.add(Competitor(business_id=biz.id, name="Local loose namkeen seller", product="Loose namkeen",
                              price=15.0, location="Kukshi haat", strength="Very cheap",
                              weakness="No packaging, hygiene concerns", differentiator="Our sealed branded 200g packs"))

        # ---------------- government schemes (source-backed, real) ----------------
        schemes = [
            {
                "name": "PM Vishwakarma",
                "authority": "Ministry of Micro, Small and Medium Enterprises (MoMSME)",
                "purpose": "Support for traditional artisans and craftspeople with skilling, toolkits, and collateral-free credit.",
                "eligibility": "Indian citizen engaged in one of 18 traditional trades (carpenter, blacksmith, potter, cobbler, tailor, barber, etc.), aged 18+, self-employed or working in the family trade. Not a beneficiary of PM SVANidhi in same period.",
                "benefits": "Free skilling (5-7 days) with stipend, toolkit incentive up to Rs.15,000 (as e-RUPI voucher), collateral-free enterprise loans in two tranches (Rs.5 lakh then Rs.10 lakh) at concessional interest with government interest subvention.",
                "funding_type": "LOAN_PLUS_SUBSIDY",
                "required_documents": ["Aadhaar", "Bank account", "Ration card (if asked)", "Mobile number linked to Aadhaar"],
                "application_process": "Register at pmvishwakarma.gov.in or through a CSC (Common Service Centre) with Aadhaar-based biometric authentication.",
                "official_source": "https://pmvishwakarma.gov.in",
                "applicable_states": None,
                "applicable_categories": ["Handicrafts", "Textiles & Tailoring"],
                "applicable_stages": ["IDEA", "STARTING", "EXISTING", "EXPANSION", "STRUGGLING"],
                "min_investment": None, "max_investment": 1500000,
            },
            {
                "name": "PMMY — Pradhan Mantri Mudra Yojana (Shishu/Kishore/Tarun)",
                "authority": "Ministry of Finance, Government of India (via MUDRA, all scheduled banks)",
                "purpose": "Collateral-free micro-enterprise loans for non-farm income-generating activity.",
                "eligibility": "Any non-corporate, non-farm small business with turnover below Rs.10 crore. Shishu up to Rs.50,000; Kishore Rs.50,001-5 lakh; Tarun Rs.5-10 lakh (plus Tarun Plus up to Rs.20 lakh for previous successful Tarun borrowers).",
                "benefits": "Collateral-free term loan/working capital through banks, MFIs, NBFCs. Concessional interest vs market; no processing fee for Shishu in many banks.",
                "funding_type": "LOAN",
                "required_documents": ["Aadhaar", "PAN", "Bank statements (6-12 months)", "Proof of business", "Quotation of equipment/machinery"],
                "application_process": "Apply at any bank branch or online at www.udyamimitra.in; choose category Shishu/Kishore/Tarun based on need.",
                "official_source": "https://www.mudra.org.in",
                "applicable_states": None,
                "applicable_categories": None,
                "applicable_stages": ["IDEA", "STARTING", "EXISTING", "EXPANSION", "STRUGGLING"],
                "min_investment": None, "max_investment": 2000000,
            },
            {
                "name": "PMEGP — Prime Minister's Employment Generation Programme",
                "authority": "Ministry of MSME with KVIC as nodal agency",
                "purpose": "Subsidy-backed bank credit to set up new micro-enterprises (manufacturing or service).",
                "eligibility": "Individuals above 18 years; 8th pass required only for projects above Rs.10 lakh (manufacturing) / Rs.5 lakh (service). Only NEW units. No other government subsidy for the same project.",
                "benefits": "Margin money subsidy: 15-25% for rural projects (higher for special categories) on project costs up to Rs.50 lakh (manufacturing) / Rs.20 lakh (service); rest is bank loan.",
                "funding_type": "LOAN_PLUS_SUBSIDY",
                "required_documents": ["Aadhaar", "Project report", "Caste/category certificate if applicable", "Education proof if project > Rs.10 lakh"],
                "application_process": "Apply online at www.kviconline.gov.in/pmegpeportal; attend EDP training if selected; bank sanctions after appraisal.",
                "official_source": "https://www.kviconline.gov.in/pmegpeportal",
                "applicable_states": None,
                "applicable_categories": None,
                "applicable_stages": ["IDEA", "STARTING"],
                "min_investment": 50000, "max_investment": 5000000,
            },
            {
                "name": "PM Formalisation of Micro Food Processing Enterprises (PMFME)",
                "authority": "Ministry of Food Processing Industries (MoFPI)",
                "purpose": "Support for micro food-processing units: credit-linked subsidy for machinery, working capital, and training.",
                "eligibility": "Existing micro food processing enterprises, FPOs, SHGs, co-operatives; individual micro units for machinery upgrade. ODOP (One District One Product) alignment preferred.",
                "benefits": "Credit-linked capital subsidy of 35% of eligible project cost, maximum Rs.10 lakh per unit, plus seed capital and training support.",
                "funding_type": "LOAN_PLUS_SUBSIDY",
                "required_documents": ["Aadhaar", "Udyam registration", "Bank details", "Project report", "FSSAI licence (for food)"],
                "application_process": "Apply through the District Resource Person (DRP) or online at pmfme.mofpi.gov.in; scheme runs through banks with NABARD.",
                "official_source": "https://pmfme.mofpi.gov.in",
                "applicable_states": None,
                "applicable_categories": ["Food Processing", "Dairy"],
                "applicable_stages": ["STARTING", "EXISTING", "EXPANSION", "STRUGGLING"],
                "min_investment": None, "max_investment": 3000000,
            },
            {
                "name": "Stand-Up India",
                "authority": "Department of Financial Services, Ministry of Finance",
                "purpose": "Bank loans for greenfield enterprises by SC/ST and women entrepreneurs.",
                "eligibility": "SC/ST or woman entrepreneur, age above 18, setting up a NEW manufacturing, services, trading or agri-allied enterprise.",
                "benefits": "Loans from Rs.10 lakh to Rs.1 crore for greenfield ventures; margin money up to 25% can come from government/other schemes; rupee term loan/overdraft.",
                "funding_type": "LOAN",
                "required_documents": ["Aadhaar", "PAN", "Project report", "Caste certificate (for SC/ST)", "Bank statements"],
                "application_process": "Apply via the Stand-Up India portal (www.standupmitra.in) or at any scheduled bank branch; handholding support via SIDBI.",
                "official_source": "https://www.standupmitra.in",
                "applicable_states": None,
                "applicable_categories": None,
                "applicable_stages": ["IDEA", "STARTING"],
                "min_investment": 100000, "max_investment": 10000000,
            },
            {
                "name": "Pradhan Mantri SVANidhi (Street Vendors)",
                "authority": "Ministry of Housing and Urban Affairs",
                "purpose": "Working capital micro-loan for street vendors.",
                "eligibility": "Street vendors with a certificate of vending or survey identification (urban areas).",
                "benefits": "Collateral-free working capital loan: Rs.10,000 (first), Rs.20,000 (second), Rs.50,000 (third); 7% interest subsidy on timely repayment; cashback on digital transactions.",
                "funding_type": "LOAN",
                "required_documents": ["Aadhaar", "Certificate of Vending / LOU from ULB", "Bank account"],
                "application_process": "Apply at lendwithcare SVANidhi portal (pmsvanidhi.mohua.gov.in) or via CSC/SHG; loan disbursed through banks/MFIs/ NBFCs.",
                "official_source": "https://pmsvanidhi.mohua.gov.in",
                "applicable_states": None,
                "applicable_categories": ["Retail Shop", "Food Processing"],
                "applicable_stages": ["EXISTING", "STRUGGLING", "STARTING"],
                "min_investment": None, "max_investment": 100000,
            },
            {
                "name": "National Livestock Mission — Entrepreneurship (Poultry/Goat/Dairy)",
                "authority": "Department of Animal Husbandry & Dairying, Ministry of Fisheries, Animal Husbandry and Dairying",
                "purpose": "Capital support to set up or expand poultry, sheep/goat, piggery and dairy ventures.",
                "eligibility": "Individual entrepreneurs, FPOs, SHGs, Section-8 companies setting up livestock enterprises; state implementations vary.",
                "benefits": "Capital subsidy 50% of capital cost up to Rs.50 lakh for eligible projects through NABARD channel; varies by activity and state.",
                "funding_type": "LOAN_PLUS_SUBSIDY",
                "required_documents": ["Aadhaar", "Project report (DPR)", "Land/shed proof", "Bank details", "Training certificate (if required by state)"],
                "application_process": "Apply through NABARD district offices or state animal husbandry department as per state portal.",
                "official_source": "https://dahd.nic.in / https://www.nabard.org",
                "applicable_states": None,
                "applicable_categories": ["Poultry & Livestock", "Dairy"],
                "applicable_stages": ["IDEA", "STARTING", "EXPANSION"],
                "min_investment": 100000, "max_investment": 10000000,
                "needs_verification": True,
            },
            {
                "name": "Madhya Pradesh Mukhyamantri Yuva Udyami / Swarozgar schemes",
                "authority": "Government of Madhya Pradesh (MSME Department)",
                "purpose": "State support for local youth and women to start micro units; interest subsidy and margin money in some schemes.",
                "eligibility": "MP domicile, age typically 18-45, family income limits may apply; scheme details change — verify with District Trade & Industries Centre (DTIC).",
                "benefits": "Margin money assistance and interest subsidy on bank loans for setting up units in MP (amounts vary by current scheme notification).",
                "funding_type": "LOAN_PLUS_SUBSIDY",
                "required_documents": ["Samagra ID", "Aadhaar", "Domicile", "Project report", "Bank details"],
                "application_process": "Register on the MP MSME portal or visit the District Trade & Industries Centre (DTIC) in your district.",
                "official_source": "https://msme.mp.gov.in",
                "applicable_states": ["Madhya Pradesh"],
                "applicable_categories": None,
                "applicable_stages": ["IDEA", "STARTING", "EXPANSION"],
                "min_investment": None, "max_investment": 5000000,
                "needs_verification": True,
            },
        ]
        for s in schemes:
            if db.query(GovernmentScheme).filter(GovernmentScheme.name == s["name"]).first():
                continue
            row = GovernmentScheme(
                name=s["name"], authority=s["authority"], purpose=s["purpose"],
                eligibility=s["eligibility"], benefits=s["benefits"], funding_type=s["funding_type"],
                required_documents=s["required_documents"], application_process=s["application_process"],
                official_source=s["official_source"], applicable_states=s.get("applicable_states"),
                applicable_categories=s.get("applicable_categories"), applicable_stages=s.get("applicable_stages"),
                min_investment=s.get("min_investment"), max_investment=s.get("max_investment"),
                last_verified_date=datetime(2026, 1, 15, tzinfo=timezone.utc),
                needs_verification=s.get("needs_verification", False),
            )
            db.add(row)
            db.flush()
            db.add(SchemeSource(scheme_id=row.id, title=s["name"] + " — Official portal",
                                url=s["official_source"], source_type="OFFICIAL"))

        # ---------------- knowledge base (RAG) ----------------
        kb = [
            ("Financial literacy basics", "finance", """
Break-even means the point where your total sales exactly cover your total costs. Below this point you are losing money; above it you are making profit.
To find break-even units: divide your monthly fixed costs by the profit you make on each unit (selling price minus variable cost per unit).
Contribution margin is the share of each sale left after paying variable costs. A higher contribution margin means each sale contributes more towards fixed costs and profit.
Working capital is the money needed to run daily operations: buying raw material, paying wages, transport, before customer payments arrive. A common rule is to keep 3 months of expenses as working capital.
Return on Investment (ROI) is annual profit divided by the money you invested, expressed as a percentage. A 24% ROI means you earn back a quarter of your investment every year.
Payback period tells how many months it takes to recover your initial investment from monthly profit. Shorter is better; above 36 months usually needs re-planning.
Margin of safety shows how far your current sales are above break-even. If it is negative you are below break-even and should increase sales or cut costs before borrowing.
Cash flow is different from profit. A profitable business can still fail if cash is stuck in unsold stock or unpaid credit. Track opening cash, inflow, outflow, and closing cash every month.
            """),
            ("Starting a rural food business", "business_guide", """
Before buying equipment, talk to at least 10 potential customers about your product and price. Their answers tell you if demand is real.
Register free on the Udyam portal to get a Udyam certificate. It is needed for many schemes and builds trust with banks and buyers.
For any food business in India, an FSSAI licence or registration is legally required. Basic registration is cheap and can be done online at foscos.fssai.gov.in.
Start with a small pilot batch and sell at the weekly haat or to local kirana shops. Record what sells, at what price, and what customers say.
Compare prices from at least 3 suppliers for your main raw materials. Buying in groups with other entrepreneurs (SHG or FPO) can lower costs.
Keep daily records of sales and expenses in a simple notebook or app. Six months of clean records greatly improve loan approval chances.
Packaging matters in cities but simple clean packaging is enough to start. Sealed packs allow selling in shops beyond your village.
            """),
            ("Government schemes overview", "schemes", """
MUDRA loans under PMMY give collateral-free loans in three categories: Shishu up to Rs.50,000, Kishore up to Rs.5 lakh, Tarun up to Rs.10 lakh for non-farm businesses.
PMEGP provides a margin money subsidy for new micro units; rural manufacturing projects can get 25% subsidy, service projects slightly less, through KVIC.
PM Vishwakarma supports 18 traditional trades with training, a toolkit voucher, and collateral-free credit in two tranches.
PMFME supports micro food processing units with a 35% credit-linked subsidy up to Rs.10 lakh and helps with FSSAI, branding, and training.
Stand-Up India gives loans from Rs.10 lakh to Rs.1 crore to women and SC/ST entrepreneurs for new enterprises.
Always verify scheme details on the official portal before applying because limits and rules change. Never pay an agent who promises guaranteed approval.
            """),
            ("Marketing for village businesses", "business_guide", """
Sell where customers already gather: weekly haat, temple days, bus stands, school gates. Observe footfall before choosing a spot.
Happy customers are your best advertisement. Ask them to tell neighbours; even one rupee discount for referrals can grow sales.
WhatsApp Business is free and widely used. A simple catalogue with prices and your location helps shops place repeat orders.
Festivals like Diwali, Holi, Raksha Bandhan raise demand for sweets, snacks, gifts, and clothes. Plan stock and staff for these peaks.
Seasonal dips are normal. Plan a second product for the slow season, for example a snacks unit can make roasted grams in monsoon.
Keep quality consistent. One bad batch can lose more customers than a month of good sales gains.
            """),
        ]
        for title, cat, content in kb:
            if db.query(KnowledgeDocument).filter(KnowledgeDocument.title == title).first():
                continue
            doc = KnowledgeDocument(title=title, category=cat, language="en", is_active=True)
            db.add(doc)
            db.flush()
            for i, chunk in enumerate(chunk_text(content)):
                db.add(KnowledgeChunk(
                    document_id=doc.id, chunk_index=i, content=chunk,
                    embedding=embed_text(chunk),
                    metadata_json={"category": cat, "language": "en", "title": title},
                ))

        db.commit()
        print("Seed data created: admin@gum.in / Admin@1234, demo@gum.in / Demo@1234")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
