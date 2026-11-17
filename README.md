# BeneSim - Mineral Processing Simulation Suite

BeneSim is a steady-state simulator for mineral processing unit operations, built as a
final-year CEP at the Department of Mining Engineering, UET Lahore. Every model follows
R.P. King, *Modeling and Simulation of Mineral Processing Systems*, 2nd ed., SME, 2012,
and is checked against the book's worked examples. It runs in the browser as a
Streamlit app, works offline, and exports results to Excel and to a Word report.

## Install (Windows, once)

```
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

## Run

Double-click `run_app.bat`, or type in a terminal in this folder:

```
.venv/Scripts/python.exe -m streamlit run app.py
```

The app opens in your browser at http://localhost:8501. Stop it with Ctrl+C.

## Test

```
.venv/Scripts/python.exe -m pytest -q
```
