# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Generates 10 additional synthetic (illustrative, not official) card terms &
conditions PDFs — distinct from the 5 cards already seeded in data/raw_pdfs/.
These are meant to be uploaded one at a time through the Ingest page's
"Add a new card" form (or POST /api/ingest/upload) to exercise the upload +
document-extraction flow with fresh cards, not auto-ingested at startup.

These are NOT real issuer documents and must not be used for real financial
decisions — same disclaimer that applies to the original 5 sample cards.

Run: python data/generate_upload_test_cards.py
Output: data/upload_test_pdfs/*.pdf
"""

import fitz  # PyMuPDF
from pathlib import Path

OUT_DIR = Path(__file__).parent / "upload_test_pdfs"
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
        filename="icici_amazon_pay.pdf",
        card_name="ICICI Amazon Pay Credit Card",
        issuer="ICICI Bank",
        title="ICICI Amazon Pay Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns Amazon Pay cashback, credited directly as Amazon Pay balance (not points).\n"
             "Base rate: 1% cashback on all eligible spends.\n"
             "Accelerated cashback on Amazon.in purchases and select partner brands."),
            ("2. Category-wise Reward Structure",
             "Amazon.in shopping (non-Prime members): 3% cashback\n"
             "Amazon.in shopping (Prime members): 5% cashback\n"
             "Flights/hotels booked via Amazon Pay travel partners: 2% cashback\n"
             "Dining, groceries, utilities: 1% cashback (base rate)\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from cashback earning"),
            ("3. Capping Rules",
             "No cap on Amazon.in accelerated cashback (3%/5%).\n"
             "Base 1% cashback on other categories: no cap.\n"
             "Fuel surcharge waiver capped at Rs. 250 per statement cycle (not cashback-related)."),
            ("4. Milestone Benefits",
             "No quarterly or annual milestone spend bonuses on this card variant."),
            ("5. Redemption Options",
             "Cashback is auto-credited as Amazon Pay balance; no point conversion needed.\n"
             "Effective value: 1 unit of cashback = Rs. 1 (already usable balance)."),
            ("6. Point Transfer Partners",
             "Not applicable. This is a cashback card with no loyalty point transfer program."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 0 (lifetime free card, no renewal fee)."),
        ],
    ),
    dict(
        filename="kotak_indigo_6e_rewards.pdf",
        card_name="Kotak IndiGo 6E Rewards Credit Card",
        issuer="Kotak Mahindra Bank",
        title="Kotak IndiGo 6E Rewards Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Co-branded airline card earning '6E Rewards' points redeemable on IndiGo flights.\n"
             "Base rate: 2 6E Rewards points per Rs. 100 spent on general categories.\n"
             "Accelerated earning on IndiGo ticket bookings."),
            ("2. Category-wise Reward Structure",
             "Flights (IndiGo bookings via airline website/app): 6 6E Rewards points per Rs. 100\n"
             "Flights (other airlines): 2 6E Rewards points per Rs. 100 (base rate)\n"
             "Hotels: 2 6E Rewards points per Rs. 100\n"
             "Dining, groceries: 2 6E Rewards points per Rs. 100\n"
             "Utilities, rent, insurance premium, fuel, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "IndiGo accelerated booking category (6x): capped at 3,000 bonus points per calendar month.\n"
             "No cap on base rate (2x) earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 2,00,000 in a calendar year: 1 complimentary IndiGo domestic companion voucher.\n"
             "Spend Rs. 5,00,000 in a calendar year: additional 5,000 bonus 6E Rewards points."),
            ("5. Redemption Options",
             "1 6E Rewards point = Rs. 1 when redeemed against IndiGo flight bookings.\n"
             "1 6E Rewards point = Rs. 0.25 for statement credit (non-travel redemption)."),
            ("6. Point Transfer Partners",
             "Not applicable. 6E Rewards points can only be redeemed on IndiGo, not transferred to\n"
             "other airline or hotel loyalty programs."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 1,500 + taxes.\n"
             "Waiver condition: Spend Rs. 1,50,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="yes_bank_marquee.pdf",
        card_name="Yes Bank Marquee Credit Card",
        issuer="Yes Bank",
        title="Yes Bank Marquee Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Premium metal card earning 'Marquee Reward Points' at a base rate of\n"
             "4 points per Rs. 100 on all eligible retail spends, with select accelerated categories."),
            ("2. Category-wise Reward Structure",
             "Flights/hotels (direct booking): 8 Marquee Reward Points per Rs. 100\n"
             "Dining: 8 Marquee Reward Points per Rs. 100\n"
             "Groceries: 4 Marquee Reward Points per Rs. 100 (base rate)\n"
             "Utilities: 4 Marquee Reward Points per Rs. 100, capped (see Section 3)\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "Utility bill payments: rewards capped at 1,000 Marquee Reward Points per statement cycle.\n"
             "Dining/travel accelerated category (8x): capped at 20,000 bonus points per calendar month.\n"
             "No cap on base-rate (4x) grocery earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 8,00,000 in a calendar year: complimentary international lounge access renewal.\n"
             "Spend Rs. 20,00,000 in a calendar year: bonus 25,000 Marquee Reward Points."),
            ("5. Redemption Options",
             "1 Marquee Reward Point = Rs. 1 for redemption against travel bookings via the Yes Bank portal.\n"
             "1 Marquee Reward Point = Rs. 0.5 for cashback / statement credit.\n"
             "1 Marquee Reward Point = Rs. 1 when transferred to airline/hotel partners (see Section 6)."),
            ("6. Point Transfer Partners",
             "Partner: Etihad Guest (airline) - Transfer ratio 4:1 (4 Marquee Points = 1 Etihad mile)\n"
             "  Minimum transfer: 2,000 Marquee Reward Points.\n"
             "Partner: Marriott Bonvoy (hotel) - Transfer ratio 4:1\n"
             "  Minimum transfer: 2,000 Marquee Reward Points."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 9,999 + taxes.\n"
             "Waiver condition: Spend Rs. 6,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="indusind_legend.pdf",
        card_name="IndusInd Legend Credit Card",
        issuer="IndusInd Bank",
        title="IndusInd Legend Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns 'Legend Points' at a base rate of 2 points per Rs. 100 spent,\n"
             "with strong accelerated earning on dining and international spends."),
            ("2. Category-wise Reward Structure",
             "Dining: 6 Legend Points per Rs. 100\n"
             "Flights/hotels (international bookings): 4 Legend Points per Rs. 100\n"
             "Flights/hotels (domestic bookings): 2 Legend Points per Rs. 100 (base rate)\n"
             "Groceries, utilities: 2 Legend Points per Rs. 100\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "Dining accelerated category (6x): capped at 6,000 bonus points per calendar month.\n"
             "International travel category (4x): capped at 10,000 bonus points per calendar month.\n"
             "No cap on base-rate (2x) earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 5,00,000 in a calendar year: 1 complimentary domestic golf round voucher set.\n"
             "No quarterly milestone bonus points on this card variant."),
            ("5. Redemption Options",
             "1 Legend Point = Rs. 1 for redemption against dining and travel vouchers.\n"
             "1 Legend Point = Rs. 0.4 for cashback / statement credit."),
            ("6. Point Transfer Partners",
             "Partner: British Airways Executive Club (airline) - Transfer ratio 3:1\n"
             "  Minimum transfer: 1,500 Legend Points.\n"
             "Partner: ITC Hotels Culinaire (hotel) - Transfer ratio 2:1\n"
             "  Minimum transfer: 1,000 Legend Points."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 4,999 + taxes.\n"
             "Waiver condition: Spend Rs. 3,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="rbl_shoprite.pdf",
        card_name="RBL Bank ShopRite Credit Card",
        issuer="RBL Bank",
        title="RBL Bank ShopRite Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns 'ShopRite Points' at a base rate of 2 points per Rs. 100 spent,\n"
             "targeted at everyday retail, grocery, and utility bill spends."),
            ("2. Category-wise Reward Structure",
             "Groceries (supermarket/online grocery apps): 10 ShopRite Points per Rs. 100\n"
             "Utilities (online bill payments): 5 ShopRite Points per Rs. 100, capped (see Section 3)\n"
             "Dining: 2 ShopRite Points per Rs. 100 (base rate)\n"
             "Flights, hotels: 2 ShopRite Points per Rs. 100 (base rate)\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "Grocery accelerated category (10x): capped at 5,000 bonus points per calendar month.\n"
             "Utility bill payments: rewards capped at 1,500 ShopRite Points per statement cycle.\n"
             "No cap on base-rate (2x) earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 1,00,000 in a calendar quarter: bonus 1,000 ShopRite Points."),
            ("5. Redemption Options",
             "1 ShopRite Point = Rs. 0.5 for cashback / statement credit.\n"
             "1 ShopRite Point = Rs. 0.75 for redemption against partner grocery/retail vouchers."),
            ("6. Point Transfer Partners",
             "Not applicable. This card has no airline or hotel point transfer program."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 1,500 + taxes.\n"
             "Waiver condition: Spend Rs. 1,50,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="idfc_first_wealth.pdf",
        card_name="IDFC FIRST Wealth Credit Card",
        issuer="IDFC FIRST Bank",
        title="IDFC FIRST Wealth Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Lifetime-free premium card earning 'FIRST Reward Points' at a base rate of\n"
             "3 points per Rs. 100 on eligible offline spends and 10 points per Rs. 100 online."),
            ("2. Category-wise Reward Structure",
             "Online spends (e-commerce, OTA bookings, food delivery): 10 FIRST Reward Points per Rs. 100\n"
             "Flights/hotels (online booking): 10 FIRST Reward Points per Rs. 100\n"
             "Dining, groceries (offline): 3 FIRST Reward Points per Rs. 100 (base rate)\n"
             "Utilities: 3 FIRST Reward Points per Rs. 100\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "No cap on either the 10x online or 3x offline earning categories.\n"
             "Rewards never expire on this card variant (no expiry cap)."),
            ("4. Milestone Benefits",
             "No milestone/quarterly bonus benefits; rewards are purely transaction-rate based."),
            ("5. Redemption Options",
             "1 FIRST Reward Point = Rs. 0.25 for cashback / statement credit.\n"
             "1 FIRST Reward Point = Rs. 0.30 for redemption against travel bookings via the IDFC FIRST portal."),
            ("6. Point Transfer Partners",
             "Partner: Cathay Pacific Asia Miles (airline) - Transfer ratio 5:1\n"
             "  Minimum transfer: 2,500 FIRST Reward Points."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 0 (lifetime free card, no renewal fee, no spend condition)."),
        ],
    ),
    dict(
        filename="scb_easemytrip.pdf",
        card_name="Standard Chartered EaseMyTrip Credit Card",
        issuer="Standard Chartered Bank",
        title="Standard Chartered EaseMyTrip Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Travel-focused co-branded card earning cashback/vouchers primarily on\n"
             "EaseMyTrip bookings, with reward points on general spends.\n"
             "Base rate: 1 Reward Point per Rs. 100 on general categories."),
            ("2. Category-wise Reward Structure",
             "Flights/hotels booked via EaseMyTrip: 20% instant discount (not points-based)\n"
             "Flights/hotels (other travel portals): 1 Reward Point per Rs. 100 (base rate)\n"
             "Dining, groceries: 1 Reward Point per Rs. 100\n"
             "Utilities, rent, insurance premium, fuel, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "EaseMyTrip discount category: capped at Rs. 3,000 discount per calendar quarter.\n"
             "No cap on base-rate (1x) point earning on other categories."),
            ("4. Milestone Benefits",
             "Spend Rs. 3,00,000 in a calendar year: 1 complimentary domestic flight voucher via EaseMyTrip."),
            ("5. Redemption Options",
             "1 Reward Point = Rs. 0.25 for cashback / statement credit.\n"
             "EaseMyTrip discounts are applied instantly at checkout, not via point redemption."),
            ("6. Point Transfer Partners",
             "Not applicable. Reward Points on this card cannot be transferred to airline or hotel\n"
             "loyalty programs; the primary benefit is the EaseMyTrip booking discount."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 999 + taxes.\n"
             "Waiver condition: Spend Rs. 1,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="hsbc_cashback.pdf",
        card_name="HSBC Cashback Credit Card",
        issuer="HSBC Bank",
        title="HSBC Cashback Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Straightforward cashback card with a flat accelerated rate on online spends\n"
             "and a modest base rate elsewhere.\n"
             "Base rate: 1.5% cashback on all eligible spends."),
            ("2. Category-wise Reward Structure",
             "Online spends (all categories, e-commerce and OTA bookings): 3% cashback\n"
             "Flights/hotels (booked online): 3% cashback\n"
             "Dining, groceries, utilities (offline): 1.5% cashback (base rate)\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from cashback earning"),
            ("3. Capping Rules",
             "Online accelerated cashback (3%): capped at Rs. 1,000 per statement cycle.\n"
             "Base 1.5% cashback: capped at Rs. 500 per statement cycle."),
            ("4. Milestone Benefits",
             "No milestone/quarterly bonus benefits on this card variant."),
            ("5. Redemption Options",
             "Cashback is auto-credited to the statement; no point conversion needed.\n"
             "Effective value: 1 unit of cashback = Rs. 1 (already cash, no valuation assumption required)."),
            ("6. Point Transfer Partners",
             "Not applicable. This is a cashback card with no loyalty point transfer program."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 750 + taxes.\n"
             "Waiver condition: Spend Rs. 1,20,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="au_zenith.pdf",
        card_name="AU Small Finance Bank Zenith Credit Card",
        issuer="AU Small Finance Bank",
        title="AU Small Finance Bank Zenith Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Earns 'Zenith Reward Points' at a base rate of 2 points per Rs. 100 spent,\n"
             "with accelerated earning on dining and household categories."),
            ("2. Category-wise Reward Structure",
             "Dining: 5 Zenith Reward Points per Rs. 100\n"
             "Groceries: 5 Zenith Reward Points per Rs. 100, capped (see Section 3)\n"
             "Flights, hotels: 2 Zenith Reward Points per Rs. 100 (base rate)\n"
             "Utilities: 2 Zenith Reward Points per Rs. 100\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "Dining/grocery accelerated category (5x): capped at 4,000 bonus points per calendar month.\n"
             "No cap on base-rate (2x) travel/utility earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 2,50,000 in a calendar year: bonus 5,000 Zenith Reward Points."),
            ("5. Redemption Options",
             "1 Zenith Reward Point = Rs. 0.5 for cashback / statement credit.\n"
             "1 Zenith Reward Point = Rs. 0.75 for redemption against partner retail vouchers."),
            ("6. Point Transfer Partners",
             "Not applicable. This card has no airline or hotel point transfer program."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 1,999 + taxes.\n"
             "Waiver condition: Spend Rs. 1,50,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
    dict(
        filename="federal_bank_celesta.pdf",
        card_name="Federal Bank Celesta Credit Card",
        issuer="Federal Bank",
        title="Federal Bank Celesta Credit Card - Reward Program Terms (Sample)",
        sections=[
            ("1. Reward Program Overview",
             "Premium travel-oriented card earning 'Celesta Points' at a base rate of\n"
             "3 points per Rs. 100, with strong accelerated earning on international travel."),
            ("2. Category-wise Reward Structure",
             "Flights/hotels (international bookings): 9 Celesta Points per Rs. 100\n"
             "Flights/hotels (domestic bookings): 5 Celesta Points per Rs. 100\n"
             "Dining: 5 Celesta Points per Rs. 100\n"
             "Groceries, utilities: 3 Celesta Points per Rs. 100 (base rate)\n"
             "Rent, insurance premium, fuel, wallet loads, government payments:\n"
             "  EXCLUDED from points earning"),
            ("3. Capping Rules",
             "International travel accelerated category (9x): capped at 18,000 bonus points per calendar month.\n"
             "Domestic travel/dining category (5x): capped at 8,000 bonus points per calendar month.\n"
             "No cap on base-rate (3x) earning."),
            ("4. Milestone Benefits",
             "Spend Rs. 6,00,000 in a calendar year: complimentary international lounge access set.\n"
             "Spend Rs. 15,00,000 in a calendar year: bonus 30,000 Celesta Points."),
            ("5. Redemption Options",
             "1 Celesta Point = Rs. 1 for redemption against travel bookings via the Federal Bank portal.\n"
             "1 Celesta Point = Rs. 0.5 for cashback / statement credit.\n"
             "1 Celesta Point = Rs. 1 when transferred to airline/hotel partners (see Section 6)."),
            ("6. Point Transfer Partners",
             "Partner: Emirates Skywards (airline) - Transfer ratio 4:1 (4 Celesta Points = 1 Skyward mile)\n"
             "  Minimum transfer: 2,000 Celesta Points.\n"
             "Partner: Accor Live Limitless / ALL (hotel) - Transfer ratio 3:1\n"
             "  Minimum transfer: 1,500 Celesta Points."),
            ("7. Annual Fee & Waiver",
             "Annual fee: Rs. 7,500 + taxes.\n"
             "Waiver condition: Spend Rs. 5,00,000 or more in the preceding year to waive renewal fee."),
        ],
    ),
]


if __name__ == "__main__":
    for card in CARDS:
        write_pdf(card["filename"], card["title"], card["sections"])
    print(f"\nGenerated {len(CARDS)} sample card PDFs for upload testing in {OUT_DIR}")
    print("\nCard name / Issuer pairs (use these exact values when uploading via the Ingest page):")
    for card in CARDS:
        print(f"  {card['card_name']}  |  {card['issuer']}  |  {card['filename']}")
