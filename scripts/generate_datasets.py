"""Reproducible Synthetic Dataset Generator for NGO Intelligence.

Fixed seed = 42. All data generated here is clearly marked as synthetic
demonstration data for academic mini-project testing and model evaluation.
Generates:
  - datasets/donors.csv
  - datasets/donations.csv
  - datasets/inventory.csv
  - datasets/beneficiaries.csv
  - datasets/distributions.csv
  - datasets/feedback.csv
  - datasets/volunteers.csv
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

SEED = int(os.getenv("RANDOM_SEED", "42"))
BASE_DIR = Path(__file__).resolve().parent.parent
DATASETS_DIR = BASE_DIR / "datasets"

CITIES = ["Bengaluru", "Mumbai", "Pune", "Hyderabad", "Chennai", "Delhi", "Kochi", "Jaipur"]
DONOR_TYPES = ["Individual", "Corporate", "Foundation", "Community Group"]
CATEGORIES = ["Money", "Food", "Clothes", "Medicines", "Educational materials", "Other resources"]
PAYMENT_METHODS = ["Bank Transfer", "UPI", "Card", "Cash", "Cheque", "In-Kind Dropoff"]
INV_ITEMS = [
    ("Rice Grain Bags", "Food", "kg", 25, 180),
    ("Wheat Flour Packs", "Food", "kg", 20, 150),
    ("Lentils & Pulses", "Food", "kg", 15, 120),
    ("Baby Nutrition Formula", "Food", "tins", 15, 90),
    ("Cooking Oil Cans", "Food", "liters", 20, 210),
    ("Winter Blankets", "Clothes", "pieces", 30, 540),
    ("Children Uniform Sets", "Clothes", "sets", 25, 720),
    ("Adult Warm Jackets", "Clothes", "pieces", 20, 720),
    ("Raincoat Ponchos", "Clothes", "pieces", 25, 600),
    ("Paracetamol Syrup", "Medicines", "bottles", 30, 110),
    ("ORS Hydration Sachets", "Medicines", "packs", 50, 140),
    ("First Aid Bandage Kits", "Medicines", "kits", 20, 320),
    ("Antibiotic Tablets", "Medicines", "strips", 40, 85),
    ("Vitamin C Drops", "Medicines", "bottles", 25, 60),
    ("School Notebooks", "Educational materials", "packs", 40, 900),
    ("Primary Textbooks Set", "Educational materials", "sets", 20, 900),
    ("Geometry & Pen Kits", "Educational materials", "kits", 30, 900),
    ("Solar Study Lamps", "Educational materials", "units", 15, 700),
    ("Water Filter Units", "Other resources", "units", 10, 720),
    ("Hygiene Essentials Kit", "Other resources", "kits", 30, 260),
]

FIRST_NAMES = [
    "Aarav", "Diya", "Rohan", "Ananya", "Karthik", "Meera", "Vikram", "Priya",
    "Arjun", "Kavya", "Siddharth", "Neha", "Rahul", "Ishita", "Nikhil", "Pooja",
    "Aditya", "Sneha", "Manish", "Riya", "Varun", "Divya", "Suresh", "Shruti",
]
LAST_NAMES = [
    "Sharma", "Patel", "Reddy", "Nair", "Iyer", "Rao", "Verma", "Deshmukh",
    "Menon", "Kulkarni", "Joshi", "Gupta", "Bhat", "Hegde", "Pillai", "Singh",
]
CORP_NAMES = [
    "Helios Tech Foundation", "BlueWave Logistics CSR", "GreenLeaf Foods Pvt Ltd",
    "NovaCare Healthcare Trust", "Meridian Bank Relief Fund", "Apex Engineering CSR",
    "Crestline Retail Cares", "Skyline Builders Trust",
]
FEEDBACK_TEMPLATES = {
    "positive": [
        "Transparency in donation utilization is excellent and the digital receipts arrive quickly.",
        "Our team loved volunteering at the weekend food distribution camp; very well organized.",
        "Impressed by how quickly the medicines reached the rural clinic after our contribution.",
        "Clear communication, respectful staff, and meaningful community impact every single month.",
        "Thank you for sharing regular impact updates—it makes me confident to keep donating.",
        "Smooth registration process and supportive coordinators during the school kit drive.",
        "Great planning for flood relief logistics; zero chaos and families felt respected.",
        "Wonderful initiative supporting children's education with lamps and notebooks.",
    ],
    "neutral": [
        "The donation portal worked fine, though I received the receipt two hours later.",
        "Weekend camp started on schedule and ended around 4 PM as communicated.",
        "I would appreciate a quick summary email listing upcoming collection drives.",
        "Process was standard; volunteer briefing took about twenty minutes before dispatch.",
        "Submitted my annual pledge form and waiting for confirmation from the coordinator.",
        "Warehouse location was easy to find with standard parking instructions.",
    ],
    "negative": [
        "Delay in dispatching food packets left several families waiting too long in the heat.",
        "Poor coordination at the volunteer check-in desk caused confusion and wasted hours.",
        "Communication about shortage of medicines was late and very frustrating for donors.",
        "Some donated blankets arrived damp because storage maintenance needs urgent improvement.",
        "Unable to get a timely response from the office regarding my pending donation receipt.",
        "Inventory mismatch meant our volunteer team drove out without enough school kits.",
    ],
}


def generate_all(seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today()
    start_date = today - timedelta(days=365 * 3)  # 36 months of realistic history

    # 1. Donors (160 synthetic donors with realistic behavioral archetypes)
    donors_rows = []
    archetypes = rng.choice(
        ["high_value", "regular", "occasional", "new", "inactive"],
        size=160,
        p=[0.12, 0.28, 0.28, 0.14, 0.18],
    )
    for idx in range(1, 161):
        arch = archetypes[idx - 1]
        if arch == "high_value" and idx <= len(CORP_NAMES) * 2:
            full_name = f"{CORP_NAMES[(idx - 1) % len(CORP_NAMES)]} #{idx}"
            dtype = rng.choice(["Corporate", "Foundation"])
        else:
            full_name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            dtype = rng.choice(DONOR_TYPES, p=[0.65, 0.15, 0.10, 0.10])

        if arch == "new":
            joined = today - timedelta(days=int(rng.integers(10, 90)))
        else:
            joined = start_date + timedelta(days=int(rng.integers(0, 750)))

        pref = rng.choice(CATEGORIES, p=[0.42, 0.20, 0.10, 0.12, 0.11, 0.05])
        donors_rows.append(
            {
                "donor_code": f"DNR-{idx:04d}",
                "full_name": full_name,
                "donor_type": dtype,
                "email": f"donor{idx}@example-synthetic.org",
                "phone": f"+91-98{rng.integers(10000000, 99999999)}",
                "city": str(rng.choice(CITIES)),
                "preferred_category": str(pref),
                "joined_date": joined.isoformat(),
                "archetype_hidden": str(arch),  # used ONLY to shape donations, dropped before saving CSV
            }
        )
    donors_df = pd.DataFrame(donors_rows)

    # 2. Donations (~1,450 realistic transactions over 36 months with seasonality + anomalies)
    donation_rows = []
    rcpt = 1
    for _, donor in donors_df.iterrows():
        arch = donor["archetype_hidden"]
        joined = date.fromisoformat(donor["joined_date"])
        if arch == "high_value":
            n_tx = int(rng.integers(14, 24))
            base_amt = float(rng.uniform(25000, 95000))
            max_days_ago = int(rng.integers(5, 60))
        elif arch == "regular":
            n_tx = int(rng.integers(10, 18))
            base_amt = float(rng.uniform(4000, 18000))
            max_days_ago = int(rng.integers(8, 75))
        elif arch == "occasional":
            n_tx = int(rng.integers(4, 9))
            base_amt = float(rng.uniform(1500, 9000))
            max_days_ago = int(rng.integers(45, 210))
        elif arch == "new":
            n_tx = int(rng.integers(1, 3))
            base_amt = float(rng.uniform(1000, 6500))
            max_days_ago = int(rng.integers(2, 40))
        else:  # inactive
            n_tx = int(rng.integers(2, 6))
            base_amt = float(rng.uniform(1200, 7500))
            max_days_ago = int(rng.integers(220, 560))

        latest_possible = today - timedelta(days=max_days_ago)
        if latest_possible < joined:
            latest_possible = min(today - timedelta(days=2), joined + timedelta(days=10))
        span = max((latest_possible - joined).days, 1)

        for _ in range(n_tx):
            tx_date = joined + timedelta(days=int(rng.integers(0, span + 1)))
            if tx_date > today:
                tx_date = today - timedelta(days=int(rng.integers(1, 10)))

            # Seasonal multiplier (festival/winter giving peak in Oct-Dec & fiscal year end Mar)
            month_factor = 1.0
            if tx_date.month in (10, 11, 12):
                month_factor = 1.38
            elif tx_date.month in (3,):
                month_factor = 1.25
            elif tx_date.month in (6, 7):
                month_factor = 0.88

            cat = (
                donor["preferred_category"]
                if rng.random() < 0.65
                else str(rng.choice(CATEGORIES, p=[0.40, 0.22, 0.10, 0.12, 0.11, 0.05]))
            )
            amount = max(250.0, round(base_amt * month_factor * float(rng.normal(1.0, 0.22)), 2))
            if cat == "Money":
                qty = amount
                unit = "INR"
                method = str(rng.choice(["Bank Transfer", "UPI", "Card", "Cheque"], p=[0.35, 0.40, 0.18, 0.07]))
            else:
                qty = round(max(1.0, amount / float(rng.uniform(90, 450))), 1)
                unit = {"Food": "kg", "Clothes": "pieces", "Medicines": "packs", "Educational materials": "kits"}.get(cat, "units")
                method = str(rng.choice(["In-Kind Dropoff", "Bank Transfer", "UPI"], p=[0.70, 0.20, 0.10]))

            donation_rows.append(
                {
                    "receipt_number": f"RCPT-{tx_date.year}-{rcpt:05d}",
                    "donor_code": donor["donor_code"],
                    "category": cat,
                    "amount": amount,
                    "quantity": qty,
                    "unit": unit,
                    "donation_date": tx_date.isoformat(),
                    "payment_method": method,
                    "status": str(rng.choice(["Completed", "Verified", "Pending"], p=[0.78, 0.17, 0.05])),
                    "description": f"Synthetic {cat.lower()} contribution",
                }
            )
            rcpt += 1

    # Inject 18 realistic unusual transactions for Isolation Forest review demos
    for _ in range(18):
        donor = donors_df.sample(1, random_state=int(rng.integers(1, 10000))).iloc[0]
        tx_date = today - timedelta(days=int(rng.integers(5, 350)))
        cat = str(rng.choice(["Money", "Food", "Medicines"]))
        spike_amt = round(float(rng.uniform(220000, 680000)), 2)
        donation_rows.append(
            {
                "receipt_number": f"RCPT-{tx_date.year}-{rcpt:05d}",
                "donor_code": donor["donor_code"],
                "category": cat,
                "amount": spike_amt,
                "quantity": spike_amt if cat == "Money" else round(spike_amt / 200, 1),
                "unit": "INR" if cat == "Money" else "units",
                "donation_date": tx_date.isoformat(),
                "payment_method": "Bank Transfer",
                "status": "Verified",
                "description": "High-value contribution flagged for routine audit review",
            }
        )
        rcpt += 1

    donations_df = pd.DataFrame(donation_rows).sort_values("donation_date").reset_index(drop=True)
    # Remove hidden column before saving donors.csv
    donors_clean_df = donors_df.drop(columns=["archetype_hidden"]).copy()

    # Aggregate donor summary fields into donors.csv
    agg = (
        donations_df.groupby("donor_code")
        .agg(
            total_contributed=("amount", "sum"),
            donation_count=("receipt_number", "count"),
            last_donation_date=("donation_date", "max"),
        )
        .reset_index()
    )
    donors_clean_df = donors_clean_df.merge(agg, on="donor_code", how="left")
    donors_clean_df["total_contributed"] = donors_clean_df["total_contributed"].fillna(0.0).round(2)
    donors_clean_df["donation_count"] = donors_clean_df["donation_count"].fillna(0).astype(int)

    # 3. Inventory (30 realistic batches including low-stock and near-expiry items)
    inv_rows = []
    for i in range(1, 31):
        name, cat, unit, min_stock, shelf_days = INV_ITEMS[(i - 1) % len(INV_ITEMS)]
        batch_suffix = f"Batch {(i - 1) // len(INV_ITEMS) + 1}"
        # Intentionally create varied quantities & expiry windows
        mode = i % 5
        if mode == 0:  # Near expiry & high quantity (High risk)
            qty = round(float(rng.uniform(80, 220)), 1)
            expiry = today + timedelta(days=int(rng.integers(5, 28)))
            avg_daily = round(float(rng.uniform(0.8, 2.2)), 2)
        elif mode == 1:  # Low stock
            qty = round(float(rng.uniform(2, max(min_stock - 2, 4))), 1)
            expiry = today + timedelta(days=int(rng.integers(45, shelf_days)))
            avg_daily = round(float(rng.uniform(2.5, 6.0)), 2)
        elif mode == 2:  # Healthy stock
            qty = round(float(rng.uniform(min_stock * 2.5, min_stock * 6)), 1)
            expiry = today + timedelta(days=int(rng.integers(120, shelf_days + 180)))
            avg_daily = round(float(rng.uniform(1.5, 5.0)), 2)
        else:
            qty = round(float(rng.uniform(min_stock * 0.9, min_stock * 4.0)), 1)
            expiry = today + timedelta(days=int(rng.integers(20, shelf_days)))
            avg_daily = round(float(rng.uniform(1.0, 4.5)), 2)

        received = today - timedelta(days=int(rng.integers(5, 90)))
        inv_rows.append(
            {
                "item_code": f"INV-{i:04d}",
                "item_name": f"{name} ({batch_suffix})",
                "category": cat,
                "quantity": qty,
                "unit": unit,
                "expiry_date": expiry.isoformat() if cat in {"Food", "Medicines", "Other resources"} else "",
                "storage_location": str(rng.choice(["Central Hub A", "Cold Room B", "North Depot", "South Clinic Store"])),
                "minimum_stock": float(min_stock),
                "date_received": received.isoformat(),
                "avg_daily_consumption": avg_daily,
            }
        )
    inventory_df = pd.DataFrame(inv_rows)

    # 4. Beneficiaries (120 synthetic anonymized households)
    ben_rows = []
    for i in range(1, 121):
        family_size = int(rng.integers(1, 9))
        need = str(rng.choice(["Food", "Clothes", "Medicines", "Educational materials"], p=[0.42, 0.16, 0.24, 0.18]))
        # Correlate urgency realistically with family size & medical/food need
        base_u = 0.0
        base_u += 1.2 if family_size >= 5 else (0.5 if family_size >= 3 else 0.0)
        base_u += 1.0 if need in {"Medicines", "Food"} else 0.2
        base_u += float(rng.normal(0, 0.6))
        if base_u >= 2.2:
            urg, uscore = "Critical", 4
        elif base_u >= 1.4:
            urg, uscore = "High", 3
        elif base_u >= 0.7:
            urg, uscore = "Medium", 2
        else:
            urg, uscore = "Low", 1
        reg_date = today - timedelta(days=int(rng.integers(10, 900)))
        ben_rows.append(
            {
                "beneficiary_code": f"BEN-{i:04d}",
                "display_name": f"Household {i:03d} ({rng.choice(LAST_NAMES)} Family)",
                "anonymized_id": f"HH-ANON-{i:04d}",
                "location": str(rng.choice(CITIES)) + f" Ward {int(rng.integers(1, 18))}",
                "family_size": family_size,
                "primary_need": need,
                "requirements_detail": f"Requires regular {need.lower()} assistance for {family_size} member(s)",
                "urgency_level": urg,
                "urgency_score": uscore,
                "assistance_count": int(rng.integers(0, 14)),
                "current_status": str(rng.choice(["Active", "Active", "Active", "Supported", "Pending Review"])),
                "registered_date": reg_date.isoformat(),
            }
        )
    beneficiaries_df = pd.DataFrame(ben_rows)

    # 5. Volunteers (32 synthetic volunteers)
    vol_rows = []
    skill_pool = [
        "First Aid, Triage", "Logistics, Driving", "Inventory Management",
        "Teaching, Mentoring", "Community Outreach", "Cooking, Nutrition",
        "Data Entry, Reporting", "Medical Support",
    ]
    for i in range(1, 33):
        joined = today - timedelta(days=int(rng.integers(20, 720)))
        vol_rows.append(
            {
                "volunteer_code": f"VOL-{i:04d}",
                "full_name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                "email": f"volunteer{i}@example-synthetic.org",
                "phone": f"+91-97{rng.integers(10000000, 99999999)}",
                "city": str(rng.choice(CITIES)),
                "skills": str(rng.choice(skill_pool)),
                "availability": str(rng.choice(["Weekends", "Weekdays", "Evenings", "Flexible"])),
                "status": str(rng.choice(["Active", "Active", "Active", "On Leave"], p=[0.4, 0.3, 0.2, 0.1])),
                "total_hours": round(float(rng.uniform(12, 240)), 1),
                "attendance_rate": round(float(rng.uniform(68, 99)), 1),
                "joined_date": joined.isoformat(),
            }
        )
    volunteers_df = pd.DataFrame(vol_rows)

    # 6. Distributions (~720 realistic records over 24 months for demand/inventory forecasting)
    dist_rows = []
    dist_start = today - timedelta(days=730)
    for i in range(1, 721):
        d_date = dist_start + timedelta(days=int(rng.integers(0, 730)))
        inv_row = inventory_df.iloc[int(rng.integers(0, len(inventory_df)))]
        ben_row = beneficiaries_df.iloc[int(rng.integers(0, len(beneficiaries_df)))]
        # Seasonal demand surge in monsoon/winter
        season_mult = 1.35 if d_date.month in (7, 8, 11, 12, 1) else 1.0
        base_qty = 4.0 + ben_row["family_size"] * 1.4
        if inv_row["category"] == "Food":
            base_qty *= 1.8
        elif inv_row["category"] == "Medicines":
            base_qty *= 0.9
        qty = round(max(1.0, base_qty * season_mult * float(rng.normal(1.0, 0.25))), 1)
        dist_rows.append(
            {
                "distribution_code": f"DST-{d_date.year}-{i:05d}",
                "beneficiary_code": ben_row["beneficiary_code"],
                "item_code": inv_row["item_code"],
                "category": inv_row["category"],
                "quantity_distributed": qty,
                "unit": inv_row["unit"],
                "distribution_date": d_date.isoformat(),
                "status": "Completed",
                "allocation_source": str(rng.choice(["Manual", "AI Optimized"], p=[0.78, 0.22])),
                "family_size": int(ben_row["family_size"]),
                "urgency_score": int(ben_row["urgency_score"]),
            }
        )
    distributions_df = pd.DataFrame(dist_rows).sort_values("distribution_date").reset_index(drop=True)

    # 7. Feedback (150 realistic donor & volunteer comments)
    fb_rows = []
    for i in range(1, 151):
        polar = str(rng.choice(["positive", "neutral", "negative"], p=[0.56, 0.24, 0.20]))
        msg = str(rng.choice(FEEDBACK_TEMPLATES[polar]))
        source = str(rng.choice(["Donor", "Volunteer"], p=[0.58, 0.42]))
        fb_date = today - timedelta(days=int(rng.integers(1, 360)))
        fb_rows.append(
            {
                "source_type": source,
                "source_reference": f"{'DNR' if source == 'Donor' else 'VOL'}-ANON-{int(rng.integers(100, 999))}",
                "category": str(rng.choice(["Logistics", "Transparency", "Communication", "Distribution", "Support"])),
                "message": msg,
                "submitted_date": fb_date.isoformat(),
                "is_anonymized": True,
            }
        )
    feedback_df = pd.DataFrame(fb_rows)

    # Persist all CSVs
    donors_clean_df.to_csv(DATASETS_DIR / "donors.csv", index=False)
    donations_df.to_csv(DATASETS_DIR / "donations.csv", index=False)
    inventory_df.to_csv(DATASETS_DIR / "inventory.csv", index=False)
    beneficiaries_df.to_csv(DATASETS_DIR / "beneficiaries.csv", index=False)
    volunteers_df.to_csv(DATASETS_DIR / "volunteers.csv", index=False)
    distributions_df.to_csv(DATASETS_DIR / "distributions.csv", index=False)
    feedback_df.to_csv(DATASETS_DIR / "feedback.csv", index=False)

    return {
        "donors": donors_clean_df,
        "donations": donations_df,
        "inventory": inventory_df,
        "beneficiaries": beneficiaries_df,
        "volunteers": volunteers_df,
        "distributions": distributions_df,
        "feedback": feedback_df,
    }


if __name__ == "__main__":
    dfs = generate_all(SEED)
    print(f"Generated synthetic datasets in {DATASETS_DIR} (seed={SEED}):")
    for name, df in dfs.items():
        print(f"  - {name}.csv: {len(df)} rows")
