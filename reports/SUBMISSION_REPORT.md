# Zippto Night Owl: Report

**Question:** Should Zippto keep delivering groceries from midnight to 4 AM?

**Short answer:** Keep it, but change it. Stop the free night delivery, pause the two weakest cities, and test before expanding anything.

---

## What you built, in 3 lines

1. I cleaned 340,249 raw order records down to 316,981 real deliveries, removing duplicates, test orders and messy city names, and checked every step against the raw file.
2. I worked out whether each night order makes money after rider, packaging and fixed store costs, and found that night orders lose ₹21.52 each while day orders earn ₹97.17.
3. I tested free delivery as a randomised experiment on 42,000 users, then built an interactive dashboard where every chart and table can be checked and downloaded.

---

## The three things to read

| Document | What it is | Link |
|---|---|---|
| **CFO memo** (one page) | The decision, the evidence, the money, and the 90-day plan | [reports/cfo_memo.pdf](https://github.com/manjunathgoli/Zippto-Night-OWL/blob/main/reports/cfo_memo.pdf) |
| **Full report** | Method, all 12 business answers, experiment and risks. The CFO memo is the last page. | [reports/final_report.pdf](https://github.com/manjunathgoli/Zippto-Night-OWL/blob/main/reports/final_report.pdf) |
| **Interactive dashboard** | Nine pages, filters, data tables, CSV downloads | https://zippto-night-owlapp.streamlit.app/ |

---

## The decision in plain words

- **Night delivery loses money after fixed costs.** Over eight weeks, night orders lost **₹6.32 lakh** (about −₹22 per order). Day orders earned about **₹97 each**.
- **Most of the loss is two cities.** Gurugram and Hyderabad handle about 23 orders per store each night. They need about 47 to cover the store cost. Together they account for **84%** of the night loss.
- **Free delivery brings orders, but not profit.** Night orders per user rose by about **15%** over the period. But the boost faded from **+37% in week 1 to about 0% by week 8**. Over the same period, each user left the company ₹14.16 worse off.
- **Night customers do come back.** **86%** of people who ordered at night ordered again. They don't buy more during the day, though, so night delivery is not a daytime growth engine.

---

## What we recommend

1. **Stop blanket free night delivery.** Test a ₹25 fee first, because some customers may stop ordering.
2. **Pause night deliveries in Gurugram and Hyderabad** until demand reaches about 40 orders per store each night.
3. **Pilot two consolidated night stores per city** in Bengaluru and Mumbai, keeping the 15-minute promise.
4. **Expand only after eight straight weeks** of at least ₹10 margin per order.

---

## What to be careful about

- **Contribution margin is not company profit.** It leaves out salaries, technology, marketing and other overheads.
- **The experiment ran for eight weeks.** The free-delivery effect was still fading at the end, so the long-term effect is unknown.
- **The ₹25-fee outcome is a best case.** If orders hold, Bengaluru and Mumbai would move from a ₹1.02 lakh loss to a ₹1.54 lakh profit. If orders fall by 10%, they would still make about ₹0.35 lakh.
- **Randomisation is close to perfect, not exact.** Signup age differs slightly between the two groups (p = 0.009).

---

## How to check the numbers

- Every figure comes from code in this repository. `python -m src.run_pipeline` rebuilds them from the raw data.
- Every chart in the dashboard has a "View the data behind this chart" panel.
- The **Explore the Data** page lists every cleaned table, with a quality profile and CSV download.
- 23 automated reconciliation checks pass. They are listed in `reports/reconciliation_audit.csv`.
