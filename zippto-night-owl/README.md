# Zippto Night Owl

Should Zippto keep midnight-to-4 AM delivery? Short answer: keep it only with the delivery fee back and fewer night stores in Gurugram and Hyderabad.

- Report: [report/night-owl-report.pdf](report/night-owl-report.pdf)
- CFO memo: [report/cfo_memo.pdf](report/cfo_memo.pdf)
- Live dashboard: https://zippto-night-owl-pff8t9y6purxwhqyvqzvqm.streamlit.app/

## Layout
| Path | What |
|---|---|
| `sql/` | cleaning, the 12 questions, unit economics |
| `analysis/` | experiment readout, scenarios, habit check, forecast |
| `tests/check_answers.py` | second pandas implementation of the 12 answers |
| `dashboard/` | Streamlit app and its cleaned data |
| `outputs/` | result tables |

## Run it
Unzip the dataset into `data/`, then:

    pip install -r requirements.txt
    python run.py --data data
    python analysis/experiment.py data
    python analysis/extras.py data
    python tests/check_answers.py data
    streamlit run dashboard/app.py

To rebuild the PDFs: `pip install reportlab matplotlib && python report/build_pdfs.py` (needs DejaVu fonts, Linux path).
