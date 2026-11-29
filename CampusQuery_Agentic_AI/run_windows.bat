@echo off
if not exist .venv (
  py -3.12 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env (
  copy .env.example .env
  echo Created .env. Add your DashScope API key, then run this file again.
  pause
  exit /b
)
streamlit run app\main.py
