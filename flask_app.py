import os
import json

from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename
from PIL import Image
import pytesseract

from agno.agent import Agent, RunOutput
from agno.models.google import Gemini
from dotenv import load_dotenv
import httpx
import pandas as pd

load_dotenv()
GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'sandbox_uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max upload

 # ...HTML template moved to templates/index.html...

def remove_extra_blank_lines(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return '\n'.join(lines)

def insert_data_into_excel(data: list[dict], columns: list[str], filename: str = "output.xlsx") -> str:
    """
    Intelligently insert data into an Excel sheet based on given columns.

    Args:
        data (list[dict]): List of dictionaries containing the data to insert.
        columns (list[str]): List of column names to use in the Excel sheet.
        filename (str): Name of the Excel file to create or update. Defaults to "output.xlsx".

    Returns:
        str: Success message indicating the data was inserted.
    """
    # Create DataFrame from data, using only specified columns
    df = pd.DataFrame(data)
    if columns:
        # Reorder or filter columns as specified
        df = df[columns] if all(col in df.columns for col in columns) else df
    # Save to Excel
    df.to_excel(filename, index=False)
    return f"Data successfully inserted into {filename} with columns: {', '.join(df.columns)}"

@app.route('/', methods=['GET', 'POST'])
def index():
    extracted_text = None
    summary = None
    if request.method == 'POST':
        if 'image' not in request.files:
            return redirect(request.url)
        file = request.files['image']
        if file.filename == '':
            return redirect(request.url)
        if file:
            if not file.filename:
                return redirect(request.url)
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(filepath)
            try:
                img = Image.open(filepath)
                text = pytesseract.image_to_string(img)
                extracted_text = remove_extra_blank_lines(text)
                # Summarize using agno Agent and Gemini
                if extracted_text.strip():
                    agent = Agent(
                        model=Gemini(id="gemini-2.5-flash-lite", api_key=GEMINI_API_KEY),
                        tools=[insert_data_into_excel],
                        markdown=True,
                    )
                    response: RunOutput = agent.run(f"Extract transaction details from the following text and insert into Excel with columns: Amount, Date, Account (receiver account), TID (transaction ID), Sender Account. Then summarize the extracted data: {extracted_text}")
                    summary = response.content
                    # Check if Excel was created
                    excel_file = "output.xlsx"
                    if os.path.exists(excel_file):
                        summary = (summary or "") + f"\n\nData inserted into {excel_file}."
            except Exception as e:
                extracted_text = f"Error: {e}"
    return render_template('index.html', extracted_text=extracted_text, summary=summary)

if __name__ == '__main__':
    app.run(debug=True)
