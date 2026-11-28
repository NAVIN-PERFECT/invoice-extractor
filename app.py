import io
import time
import pandas as pd
import streamlit as st
from pydantic import BaseModel
from google import genai
from google.genai import types

# 1. Define the EXACT structure you want from the AI (Structured Outputs)
class InvoiceData(BaseModel):
    vendor_name: str
    invoice_number: str
    invoice_date: str
    tax_id_or_gstin: str
    subtotal: float
    tax_amount: float
    total_amount: float

# 2. Build the Web UI with Streamlit
st.title("AI Invoice PDF to Excel Extractor")
api_key = st.text_input("Enter your Gemini API Key", type="password")
uploaded_files = st.file_uploader("Upload PDF Invoices", type=["pdf"], accept_multiple_files=True)

if st.button("Extract Data") and api_key and uploaded_files:
    client = genai.Client(api_key=api_key)
    extracted_rows = []

    for file in uploaded_files:
        with st.spinner(f"Reading {file.name}..."):
            pdf_bytes = file.read()

            # 3. Call the Gemini API with auto-retry for 503 busy spikes
            for attempt in range(4):
                try:
                    response = client.models.generate_content(
                        model="gemini-3.8-flash",
                        contents=[
                            types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
                            "Extract the invoice details accurately from this PDF.",
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=InvoiceData,
                        ),
                    )
                    break
                except Exception:
                    if attempt == 3:
                        raise
                    time.sleep(5)

            # Parse the guaranteed JSON into a dictionary
            data = InvoiceData.model_validate_json(response.text).model_dump()
            data["source_file"] = file.name
            extracted_rows.append(data)

    # 4. Show the table and create a downloadable Excel file
    df = pd.DataFrame(extracted_rows)
    st.dataframe(df)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Invoices")

    st.download_button(
        label="Download Excel File",
        data=buffer.getvalue(),
        file_name="extracted_invoices.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
