"""Builds report/report.pdf and report/cfo_memo.pdf from outputs/*.csv."""
import pathlib, re
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Preformatted, Image
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]; OUT = ROOT/"outputs"; REP = ROOT/"report"
FD = "/usr/share/fonts/truetype/dejavu/"
for n, f in [("S","DejaVuSans.ttf"),("SB","DejaVuSans-Bold.ttf"),("M","DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(n, FD+f))
pdfmetrics.registerFontFamily("S", normal="S", bold="SB", italic="S", boldItalic="SB")
csv = lambda n: pd.read_csv(OUT/f"{n}.csv")

def styles(size):
    b = ParagraphStyle("b", fontName="S", fontSize=size, leading=size*1.38, spaceAfter=4)
    return dict(b=b, h1=ParagraphStyle("h1", parent=b, fontName="SB", fontSize=16, leading=20, spaceAfter=6),
        h2=ParagraphStyle("h2", parent=b, fontName="SB", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4, keepWithNext=1),
        c=ParagraphStyle("c", parent=b, fontSize=size-1.5, leading=(size-1.5)*1.3, spaceAfter=0),
        code=ParagraphStyle("code", fontName="M", fontSize=6.8, leading=8.4))

def table(rows, widths, S):
    t = Table([[Paragraph(str(x), S["c"]) for x in r] for r in rows], colWidths=[w*mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("LINEBELOW",(0,0),(-1,0),.8,colors.black), ("LINEBELOW",(0,1),(-1,-1),.25,colors.lightgrey),
        ("VALIGN",(0,0),(-1,-1),"TOP"), ("TOPPADDING",(0,0),(-1,-1),2), ("BOTTOMPADDING",(0,0),(-1,-1),2)]))
    return t

def memo():
    S = styles(9.6); P = lambda t, s="b": Paragraph(t, S[s])
    story = [P("Night Owl: keep nights, drop the free delivery, shrink where it is thin", "h1"),
      P("To: CFO &nbsp;&nbsp; Data: 3 Aug to 22 Nov 2026, cleaned delivered orders"),
      P("Decision", "h2"),
      P("<b>Do not continue nights in the current form.</b> (1) End the night fee waiver: charge ₹25 to everyone. "
        "(2) Keep four night stores in Bengaluru and Mumbai. (3) Cut Gurugram and Hyderabad to two night stores each for a 6-week trial, "
        "and close nights there if the trial misses its bar."),
      P("Today a night order loses <b>₹21.52</b> while a day order earns ₹97.17. Over 8 weeks nights lost about ₹6.3 lakh. You are right about today. "
        "Growth is partly right: people do come back, but the free delivery is not why."),
      P("Three pieces of evidence", "h2"),
      P("<b>1. The loss is the waiver plus thin stores.</b> Before store cost a night order earns ₹48.71. The ₹2,300 store-night then takes ₹70.23. "
        "By city: Bengaluru -₹1.77, Mumbai -₹9.41, Gurugram -₹50.65, Hyderabad -₹52.14."),
      P("<b>2. The free delivery bought orders that faded and never paid.</b> Night orders per user rose 14.9% overall, but the lift fell from 37% in week 1 "
        "to 0% in week 8. It did not bring in more night users (21.5% v 21.2%). Each night order earned ₹37 before store cost against ₹62 with the fee, "
        "so the waiver needed about 66% more orders to break even."),
      P("<b>3. The habit exists without the waiver.</b> 86% of night users ordered at night twice or more. Among control users who started in weeks 1-2, "
        "54% were still ordering at night in weeks 7-8 (free group: 53%). Night users' day ordering did not change."),
      P("What it is worth (weekly, at the last two weeks' run rate)", "h2"),
      table([["Plan","Night contribution per week"],["As now","-₹82,000"],["Fee restored, 16 stores","-₹40,000"],
             ["Fee restored, two stores each in Gurugram and Hyderabad","+₹24,000 if demand holds"],
             ["Fee restored, no nights in Gurugram and Hyderabad","+₹12,000"]], [115,55], S),
      P("Trial bar, set now", "h2"),
      P("Gurugram and Hyderabad must each keep at least 84% of the demand we expect with the fee (about 600 orders a week, so roughly 505). "
        "On-time must not fall below today's night 80%. Mumbai needs 1,035 orders a week and we expect 1,070, so watch it weekly."),
      P("Risks", "h2"),
      P("• <b>Removing a perk may hurt more than never offering it.</b> The test compares free with never-free, not free then charged. Roll out by city or in two steps."),
      P("• <b>Refunds.</b> The cost sheet does not deduct them. Charged in full, night margin is -₹34 and Bengaluru and Mumbai also fall below break-even at four stores. "
        "Night refunds run at 2.7% against 1.8% by day; fix that first."),
      P("• <b>Two stores is an estimate.</b> Longer rides may raise rider cost above ₹58 and lose orders. That is why it is a trial."),
      P("• <b>Short history.</b> Eight weeks, one launch, no holiday season. Night's 80% on-time also rests on a 15-minute promise (day: 10).")]
    SimpleDocTemplate(str(REP/"cfo_memo.pdf"), pagesize=A4, topMargin=14*mm, bottomMargin=12*mm, leftMargin=18*mm, rightMargin=18*mm,
                      title="Night Owl CFO memo").build(story)

def chart():
    w = csv("exp_weekly")
    fig, ax = plt.subplots(figsize=(7,2.6), dpi=200)
    ax.errorbar(w.week, w.lift_pct, yerr=[w.lift_pct-w.lo_pct, w.hi_pct-w.lift_pct], marker="o", capsize=3, color="#2a78d6")
    ax.axhline(0, color="grey", lw=.8, ls="--"); ax.set_xlabel("Week since launch"); ax.set_ylabel("Lift %")
    ax.set_title("Night orders per user: free delivery v control (95% CI)", fontsize=9)
    ax.spines[["top","right"]].set_visible(False); fig.tight_layout(); fig.savefig(REP/"novelty.png")

def report():
    S = styles(9.4); P = lambda t, s="b": Paragraph(t, S[s]); chart()
    st = [P("Zippto Night Owl: do night orders pay?", "h1"),
      P("Short answer: not today. Night orders lose ₹21.52 each, the fee waiver makes it worse, and its lift has faded. "
        "Bengaluru and Mumbai are close to break-even; Gurugram and Hyderabad are not. The one-page CFO memo with the decision is on page 1."),
      P("1. Data quality", "h2"),
      table([["Issue","Rows affected","Fix"],
        ["Same order logged by both app and legacy_pos, or logged twice","3,702 extra rows","Normalise time and city first, then drop identical rows. No duplicate order_id remains."],
        ["legacy_pos stamps in UTC, app in IST","102,224 raw rows","Add 5h30m. Duplicate pairs then match exactly, which confirms the offset."],
        ["City spellings (BLR, Bangalore, Bombay, Gurgaon, Hyd, case, spaces)","102,359 raw rows","Map to four names; agrees with each order's store city."],
        ["Test orders (C_TEST_QA, ₹1)","917 raw, 900 after de-dup","Removed."],
        ["Refunds are separate negative rows","10,005 after cleaning","Joined to the original order. Never counted as an order."],
        ["Refund rows are stamped 6 hours after the order","4,303 land in the other day/night bucket","Refund takes the original order's time."],
        ["Cancelled orders","8,661","Excluded."]], [72,32,70], S),
      Spacer(1,5),
      table([["Stage","Rows"],["Raw","340,249"],["After de-duplication","336,547"],["After removing tests","335,647"],
             ["Less refund rows (10,005) and cancelled (8,661) = delivered orders","316,981"]], [120,30], S),
      Spacer(1,4),
      P("Why it matters: leaving the UTC rows unconverted would show night share as 13.7% instead of 16.9%."),
      P("2. Unit economics (since launch)", "h2"),
      P("Margin per order = 22% × (GMV - discount) + delivery fee - rider cost by IST hour - ₹7 packaging - night store cost. "
        "Each store-night's ₹2,300 is spread over that store-night's orders. There are 896 store-nights (16 stores × 56 nights); I checked and none had zero orders.")]
    b = csv("margin_by_band")
    st.append(table([["Hour band","Orders","Net revenue","Rider","Packaging","Store","Margin","Margin after full refunds"]] +
        [[r.hour_band, f"{r.orders:,}", f"{r.net_revenue:.2f}", f"{r.rider:.2f}", f"{r.packaging:.0f}", f"{r.night_store:.2f}", f"{r.cm:.2f}", f"{r.cm_after_full_refunds:.2f}"] for r in b.itertuples()],
        [18,19,23,17,20,17,20,33], S))
    cb = csv("margin_by_city_band").pivot(index="city", columns="hour_band", values="cm")
    st += [Spacer(1,6), P("Margin per order (₹) by city and hour band:"),
      table([["City"]+list(cb.columns)] + [[c]+[f"{v:.2f}" for v in r] for c,r in cb.iterrows()], [30]+[23]*5, S),
      P("Night is the only loss-making band. Rider cost (₹58 v ₹34), lower AOV (₹475 v ₹575) and the store cost all push the same way. "
        "Break-even before any fee change is about 47 orders per store-night; the average is 33."),
      P("3. The 12 questions", "h2")]
    answers = [("Delivered orders, 16 weeks","316,981"),("Net GMV since launch, ranked","Bengaluru ₹3,21,23,772; Mumbai ₹2,91,64,027; Gurugram ₹1,70,17,373; Hyderabad ₹1,68,15,853"),
      ("Night share of orders","16.89%"),("AOV night / day","₹475.08 / ₹575.30"),("On-time night / day","80.31% / 66.58%"),
      ("Margin per order night / day","-₹21.52 / ₹97.17"),("Most negative city per night order","Hyderabad (-₹52.14)"),
      ("Night repeat rate","85.72% of 8,968 night customers"),("Refund rate night / day","2.719% / 1.810%"),
      ("Duplicate rows removed","3,702"),("Raw rows stamped in UTC","102,224"),
      ("Night orders per assigned user, free / control; lift","0.7467 / 0.6501; +14.85%")]
    st.append(table([["#","Question","Answer"]]+[[i+1,q,a] for i,(q,a) in enumerate(answers)], [8,70,96], S))
    st += [P("The query behind each answer is in the appendix.")]
    ef = csv("exp_effects").set_index("metric")
    def row(name, k=1, d=3, unit=""):
        r = ef.loc[name]; f = lambda v: f"{v*k:.{d}f}{unit}"
        return [name, f(r.control), f(r.free), f"{f(r['diff'])} [{f(r.lo)}, {f(r.hi)}]", "&lt;0.001" if r.p<.001 else f"{r.p:.3f}"]
    st += [P("4. Experiment: free delivery v control", "h2"),
      P("<b>Randomisation.</b> 20,902 control v 21,098 free (sample ratio p=0.34). City mix (p=0.49), pre-launch orders (p=0.83) and pre-launch AOV (p=0.13) are balanced. "
        "Tenure differs by 3 days (p=0.009, standardised difference 0.03). Adjusting for tenure, pre-launch orders and city leaves the effect unchanged: "
        "+0.097 night orders per user (95% CI 0.067 to 0.126)."),
      P("<b>Effects</b> over 8 weeks. Every test is at customer level; per-order metrics use clustered (delta method) errors."),
      table([["Metric","Control","Free","Difference [95% CI]","p"],
        row("Conversion (ordered at night at least once)",100,2,"%"), row("Night orders per assigned user"), row("Night AOV (INR)",1,1),
        row("Night margin per order, before store cost",1,2), row("Night margin per order, store cost in",1,2),
        row("Night margin per assigned user, before store cost",1,2), row("Day orders per assigned user"),
        row("All-day margin per assigned user, before store cost",1,2)], [66,20,20,52,16], S),
      P("Store cost per order depends on both groups' volume, so I lead with margin before store cost for the comparison. "
        "Orders per night user (3.47 v 3.07) is left out as evidence because it conditions on something the treatment could change."),
      Image(str(REP/"novelty.png"), width=170*mm, height=63*mm),
      P("<b>Novelty.</b> The lift shrinks by 0.0034 orders per user each week (95% CI 0.0025 to 0.0043, p&lt;0.001). In weeks 7-8 combined the difference is "
        "0.006 (95% CI -0.004 to 0.016), not distinguishable from zero."),
      P("<b>Could this be wrong?</b> Yes, in these ways. A small lasting lift (up to about 10%) is still possible. Everyone was assigned on launch day, so the fade "
        "cannot be separated from calendar effects except that control stayed flat. Customers in both groups share stores and riders. "
        "Several metrics were tested without correction, though the main ones are far from the threshold. None of this rescues the waiver: it needs about +66% to pay."),
      P("5. What would make nights pay", "h2"),
      P("Weekly run rate from 9 to 22 November. 'Fee restored' scales the control group's behaviour to all users. It assumes rider cost stays at ₹58.")]
    s = csv("scenarios_weekly")
    st.append(table([["City","Now","Fee restored","Break-even orders / expected","Two stores","Demand needed with two stores"]] +
        [[r.city, f"{r.actual_net_wk:,.0f}", f"{r.fee_restored_net_wk:,.0f}", f"{r.breakeven_orders_wk:,.0f} / {r.fee_orders_wk:,.0f}", f"{r.two_store_net_wk:,.0f}", f"{r.two_store_demand_needed_pct:.0f}%"] for r in s.itertuples()],
        [28,22,26,40,24,30], S))
    h = csv("habit_retention").set_index("grp"); d = csv("day_behaviour")
    fw = csv("forecast_weekly"); bt = csv("forecast_backtest")
    st += [P("₹ per week. The 'two stores' column assumes all demand is kept; I recommend it only for Gurugram and Hyderabad."),
      P("6. Habit, and do night users order more by day? (bonus)", "h2"),
      P(f"Of users who first ordered at night in weeks 1-2, {h.loc['control','active_wk7_8_pct']:.1f}% of control and {h.loc['free_delivery','active_wk7_8_pct']:.1f}% of free users were active in weeks 7-8."),
      table([["Group","Users","Day orders, 8 weeks before","Day orders, 8 weeks after"]]+
        [["Night users" if r.night_user else "Others", f"{r.users:,}", f"{r.day_orders_before:.3f}", f"{r.day_orders_after:.3f}"] for r in d.itertuples()], [40,30,50,50], S),
      P("No. Night users ordered about as much by day as others before launch and after it. This comparison is not randomised, but the experiment agrees: "
        "extra night ordering did not move day orders (+0.033, p=0.28)."),
      P("7. Night demand forecast, 23 Nov to 20 Dec (bonus)", "h2"),
      P(f"I tried three methods on a two-week holdout. Repeating the last week's weekday pattern was best (WAPE {bt.wape_pct.iloc[0]:.1f}%, against "
        f"{bt.wape_pct.iloc[1]:.1f}% and {bt.wape_pct.iloc[2]:.1f}%), so the weekly forecast is flat. It assumes today's fee setup and no festivals."),
      table([["Week"]+list(fw.columns[1:])]+[[int(r.iloc[0])]+[f"{v:,.0f}" for v in r.iloc[1:]] for _,r in fw.iterrows()], [20,30,30,30,30], S),
      P("8. Dashboard", "h2"),
      P("Streamlit app (dashboard/app.py); the live link is in the repo README. Filters: city, hour band, week, experiment group. "
        "Drill from city to store to order. Repeat rate is computed within whatever is filtered, and margin follows the cost sheet."),
      P("9. AI judgment", "h2"),
      P("I did this with Claude (Anthropic). It profiled the data, wrote the SQL, the statistics, the dashboard and the drafts of these documents."),
      P("<b>How the work was checked:</b> all 12 answers were recomputed with a separate pandas script (tests/check_answers.py); "
        "no order_id is left duplicated after cleaning; store city agrees with order city; the dashboard's night filter reproduces the SQL figures. "
        "Both implementations came from the same AI and share its reading of the definitions, so this catches coding slips, not a wrong assumption."),
      P("<b>Where it was wrong:</b> its first exploratory cut counted refund rows as orders, which showed 1,461 'night orders' before night delivery existed. "
        "That was impossible, so refunds were folded into their original orders. Its first check script also reordered day and night with a pandas expression "
        "that acts as a filter, and reported a mismatch that was not real."),
      P("Appendix: queries", "h2"),
      P("Cleaning and the orders_clean table: sql/01_clean.sql. The queries below produce the answer table.")]
    st.append(Preformatted((ROOT/"sql/02_questions.sql").read_text(), S["code"]))
    SimpleDocTemplate(str(REP/"report.pdf"), pagesize=A4, topMargin=14*mm, bottomMargin=14*mm, leftMargin=18*mm, rightMargin=18*mm,
                      title="Zippto Night Owl report").build(st)

if __name__ == "__main__":
    memo(); report()
    from pypdf import PdfWriter
    w = PdfWriter()
    w.append(str(REP/"cfo_memo.pdf")); w.append(str(REP/"report.pdf"))
    w.add_metadata({"/Title": "Zippto Night Owl report"})
    w.write(str(REP/"report.pdf"))
