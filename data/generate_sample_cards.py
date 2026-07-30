# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Generates synthetic (illustrative, not official) card terms & conditions PDFs
for the 5 cards used in this capstone's Stage 1 MVP. These are representative
of real-world reward structures but are NOT the actual issuer documents and
must not be used for real financial decisions.

Run: python data/generate_sample_cards.py
"""

import fitz  # PyMuPDF
from pathlib import Path

OUT_DIR = Path(__file__).parent / "raw_pdfs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def write_pdf(filename: str, title: str, sections: list[tuple[str, str]]):
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    page.insert_text((50, y), title, fontsize=16, fontname="helv")
    y += 30
    page.insert_text((50, y), "Effective Date: 2026-04-01 (synthetic sample document)", fontsize=9, fontname="helv")
    y += 25

    for heading, body in sections:
        if y > 760:
            page = doc.new_page()
            y = 50
        page.insert_text((50, y), heading, fontsize=12, fontname="helv")
        y += 18
        for line in body.strip("\n").split("\n"):
            if y > 770:
                page = doc.new_page()
                y = 50
            page.insert_text((60, y), line, fontsize=9.5, fontname="helv")
            y += 13
        y += 12

    path = OUT_DIR / filename
    doc.save(str(path))
    doc.close()
    print(f"Wrote {path}")


CARDS = [
    dict(
        filename="axis_atlas.pdf",
        title="Axis Bank Atlas Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Axis Atlas earns 'Edge Miles' (EDGE Rewards points) on eligible retail spends.\n"
             "Base rate: 2 EDGE Miles per Rs. 100 spent on most retail categories.\n"
             "Travel category (flights, hotels booked directly or via Travel Edge) earns\n"
             "accelerated rewards at 5 EDGE Miles per Rs. 100 spent."),
            ("2. Category-wise Reward Structure",
             "Flights (direct/airline website or Travel Edge portal): 5 EDGE Miles per Rs. 100\n"
             "Hotels (direct or via Travel Edge portal): 5 EDGE Miles per Rs. 100\n"
             "Dining: 2 EDGE Miles per Rs. 100\n"
             "Groceries: 2 EDGE Miles per Rs. 100\n"
             "Utilities: 2 EDGE Miles per Rs. 100\n"
             "Rent payments: EXCLUDED from EDGE Miles earning\n"
             "Insurance premium payments: EXCLUDED from EDGE Miles earning\n"
             "Wallet loads / gift cards: EXCLUDED from EDGE Miles earning\n"
             "Fuel: EXCLUDED from EDGE Miles earning\n"
             "Government/tax payments: EXCLUDED from EDGE Miles earning"),
            ("3. Capping Rules",
             "Travel category accelerated rewards (5x): capped at 20,000 EDGE Miles per calendar month.\n"
             "Beyond the monthly travel cap, spends continue to earn the base 2 EDGE Miles per Rs. 100.\n"
             "No cap on base category (2x) earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 3,00,000 in a calendar quarter: bonus 2,500 EDGE Miles.\n"
             "Spend Rs. 6,00,000 in a calendar quarter: additional bonus 2,500 EDGE Miles (5,000 total).\n"
             "Spend Rs. 15,00,000 in a year: complimentary Business Class companion ticket voucher."),
            ("5. Redemption Options",
             "1 EDGE Mile = Rs. 1 when redeemed for statement credit against travel spends.\n"
             "1 EDGE Mile = Rs. 2 when transferred to select airline/hotel loyalty partners (see Section 6).\n"
             "Redemption for non-travel statement credit: 1 EDGE Mile = Rs. 0.5."),
            ("6. Point Transfer Partners",
             "Partner: British Airways Executive Club (airline) - Transfer ratio 5:4 (5 EDGE Miles = 4 Avios)\n"
             "  Minimum transfer: 1,000 EDGE Miles. Maximum per month: 50,000 EDGE Miles.\n"
             "Partner: Accor Live Limitless / ALL (hotel) - Transfer ratio 5:2 (5 EDGE Miles = 2 ALL points)\n"
             "  Minimum transfer: 1,000 EDGE Miles. Maximum per month: 50,000 EDGE Miles.\n"
             "Partner: Qatar Airways Privilege Club (airline) - Transfer ratio 5:4\n"
             "  Minimum transfer: 1,000 EDGE Miles. Maximum per month: 50,000 EDGE Miles."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 5,000 + taxes.\n"
             "Waiver condition: Spend Rs. 4,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="hdfc_diners_club_black.pdf",
        title="HDFC Diners Club Black Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns HDFC Reward Points at a base rate of 5 Reward Points per Rs. 150 on\n"
             "regular retail spends. Certain categories earn 10X accelerated points."),
            ("2. Category-wise Reward Structure",
             "SmartBuy portal flight/hotel bookings: 10X (33.3 Reward Points per Rs. 150)\n"
             "Direct flight/hotel bookings (non-SmartBuy): 5 Reward Points per Rs. 150 (base rate)\n"
             "Dining (via Swiggy Dineout / partner offers): 5 Reward Points per Rs. 150\n"
             "Groceries: 5 Reward Points per Rs. 150\n"
             "Utilities: 5 Reward Points per Rs. 150, capped (see Section 3)\n"
             "Insurance premium: 5 Reward Points per Rs. 150\n"
             "Rent, wallet loads, fuel, government payments: EXCLUDED from reward earning"),
            ("3. Capping Rules",
             "Utility bill payments: rewards capped at 2,000 Reward Points per statement cycle.\n"
             "SmartBuy 10X category: capped at 15,000 bonus Reward Points per calendar month.\n"
             "No cap on base rate (5 points per Rs. 150) earning outside the categories above."),
            ("4. Milestone Benefits",
             "Spend Rs. 4,00,000 in a calendar year: complimentary club membership renewal.\n"
             "No quarterly milestone bonus points on this variant."),
            ("5. Redemption Options",
             "1 Reward Point = Rs. 1 for redemption against travel bookings via SmartBuy.\n"
             "1 Reward Point = Rs. 0.5 for cashback / statement credit.\n"
             "1 Reward Point = Rs. 1 when transferred to airline/hotel partners (see Section 6)."),
            ("6. Point Transfer Partners",
             "Partner: Singapore Airlines KrisFlyer (airline) - Transfer ratio 3:1 (3 Reward Points = 1 mile)\n"
             "  Minimum transfer: 3,000 Reward Points.\n"
             "Partner: Marriott Bonvoy (hotel) - Transfer ratio 3:1 (3 Reward Points = 1 Bonvoy point)\n"
             "  Minimum transfer: 3,000 Reward Points.\n"
             "Partner: InterMiles (airline) - Transfer ratio 4:1\n"
             "  Minimum transfer: 2,000 Reward Points."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 10,000 + taxes.\n"
             "Waiver condition: Spend Rs. 5,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="hdfc_infinia.pdf",
        title="HDFC Infinia Credit Card (Metal Edition) - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns HDFC Reward Points at 5 Reward Points per Rs. 150 on regular spends,\n"
             "with a much higher redemption value than mass-market cards.\n"
             "SmartBuy bookings earn accelerated 10X rewards."),
            ("2. Category-wise Reward Structure",
             "SmartBuy portal flight/hotel bookings: 10X (33.3 Reward Points per Rs. 150)\n"
             "Direct flight/hotel bookings: 5 Reward Points per Rs. 150 (base rate)\n"
             "Dining: 5 Reward Points per Rs. 150\n"
             "Groceries: 5 Reward Points per Rs. 150, capped monthly (see Section 3)\n"
             "Insurance premium: 5 Reward Points per Rs. 150\n"
             "Rent, wallet loads, fuel, government payments: EXCLUDED from reward earning"),
            ("3. Capping Rules",
             "Grocery spends: rewards capped at 3,000 Reward Points per statement cycle.\n"
             "SmartBuy 10X category: capped at 15,000 bonus Reward Points per calendar month.\n"
             "No cap on base-rate travel bookings made outside SmartBuy."),
            ("4. Milestone Benefits",
             "Spend Rs. 10,00,000 in a calendar year: 1 additional complimentary domestic lounge access set.\n"
             "Spend Rs. 30,00,000 in a calendar year: bonus 50,000 Reward Points."),
            ("5. Redemption Options",
             "1 Reward Point = Rs. 1 for redemption against Apple products and select travel via SmartBuy.\n"
             "1 Reward Point = Rs. 0.5 for plain cashback / statement credit.\n"
             "1 Reward Point = Rs. 1 when transferred to airline/hotel partners (see Section 6)."),
            ("6. Point Transfer Partners",
             "Partner: Singapore Airlines KrisFlyer (airline) - Transfer ratio 1:1 (1 Reward Point = 1 mile)\n"
             "  Minimum transfer: 1,000 Reward Points.\n"
             "Partner: Marriott Bonvoy (hotel) - Transfer ratio 1:1\n"
             "  Minimum transfer: 1,000 Reward Points.\n"
             "Partner: Qatar Airways Privilege Club (airline) - Transfer ratio 1:1\n"
             "  Minimum transfer: 1,000 Reward Points."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 12,500 + taxes.\n"
             "Waiver condition: Spend Rs. 10,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="amex_platinum_travel.pdf",
        title="American Express Platinum Travel Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns Membership Rewards (MR) points at a base rate of 1 MR point per Rs. 50 spent.\n"
             "Travel category spends via Amex Travel earn accelerated rewards."),
            ("2. Category-wise Reward Structure",
             "Flights/hotels booked via Amex Travel portal: 3 MR points per Rs. 50\n"
             "Direct flight/hotel bookings (airline/hotel website): 1 MR point per Rs. 50 (base rate)\n"
             "Dining: 1 MR point per Rs. 50\n"
             "Groceries: 1 MR point per Rs. 50\n"
             "Utilities, rent, wallet loads, fuel, insurance premium, government payments:\n"
             "  EXCLUDED from reward earning"),
            ("3. Capping Rules",
             "Amex Travel portal accelerated category (3x): capped at 6,000 bonus MR points per calendar month.\n"
             "No cap on base-rate (1x) earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 1,90,000 in a calendar year: 10,000 bonus MR points + travel voucher worth Rs. 3,000.\n"
             "Spend Rs. 4,00,000 in a calendar year: additional 15,000 bonus MR points."),
            ("5. Redemption Options",
             "1 MR point = Rs. 1 when redeemed for select flight/hotel vouchers via Amex Travel.\n"
             "1 MR point = Rs. 0.3 for statement credit / cashback.\n"
             "1 MR point = Rs. 1 when transferred to airline partners (see Section 6)."),
            ("6. Point Transfer Partners",
             "Partner: British Airways Executive Club (airline) - Transfer ratio 1:1\n"
             "  Minimum transfer: 1,000 MR points.\n"
             "Partner: Singapore Airlines KrisFlyer (airline) - Transfer ratio 3:1 (3 MR = 1 mile)\n"
             "  Minimum transfer: 3,000 MR points.\n"
             "No hotel transfer partners available on this card variant."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 3,500 + taxes.\n"
             "No spend-based waiver; annual fee applies every renewal year."),
        ],
    ),
    dict(
        filename="sbi_cashback.pdf",
        title="SBI Cashback Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "This card gives direct cashback credited to the statement instead of reward points.\n"
             "Base cashback: 1% on all eligible offline spends.\n"
             "Accelerated cashback: 5% on all online spends (subject to exclusions and caps)."),
            ("2. Category-wise Reward Structure",
             "Online spends (e-commerce, OTA flight/hotel booking sites, food delivery): 5% cashback\n"
             "Offline / in-store spends: 1% cashback\n"
             "Utilities (online bill pay): 5% cashback, capped separately (see Section 3)\n"
             "Groceries (online): 5% cashback\n"
             "Rent, wallet loads, fuel, insurance premium, government/tax payments, gift cards:\n"
             "  EXCLUDED from cashback earning\n"
             "Merchant EMI transactions: EXCLUDED from cashback earning"),
            ("3. Capping Rules",
             "Total 5% online cashback capped at Rs. 5,000 per statement cycle (across all online spends).\n"
             "Utility bill online payments: sub-capped at Rs. 100 per statement cycle within the overall cap.\n"
             "1% offline cashback: no cap."),
            ("4. Milestone Benefits",
             "No milestone/quarterly bonus benefits on this card; rewards are purely transaction-based cashback."),
            ("5. Redemption Options",
             "Cashback is auto-credited to the statement; no point conversion needed.\n"
             "Effective value: 1 unit of cashback = Rs. 1 (already cash, no valuation assumption required)."),
            ("6. Point Transfer Partners",
             "Not applicable. This is a cashback card with no loyalty point transfer program."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 999 + taxes.\n"
             "Waiver condition: Spend Rs. 2,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
]


if __name__ == "__main__":
    for card in CARDS:
        write_pdf(card["filename"], card["title"], card["sections"])
    print(f"\nGenerated {len(CARDS)} sample card PDFs in {OUT_DIR}")
