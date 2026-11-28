import io
import time
import pandas as pd
import streamlit as st
from pydantic import BaseModel
from google import genai
from google.genai import types

class InvoiceData(BaseModel):
    source_file: str
    vendor_name: str
    invoice_number: str
    invoice_date: str
    tax_id_or_gstin: str
    subtotal: float
    tax_amount: float
    total_amount: float

class InvoiceBatch(BaseModel):
    invoices: list[InvoiceData]

st.title("AI Invoice PDF to Excel Extractor")
api_key = st.text_input("Enter your Gemini API Key", type="password")
uploaded_files = st.file_uploader("Upload PDF Invoices", type=["pdf"], accept_multiple_files=True)

if st.button("Extract Data") and api_key and uploaded_files:
    client = genai.Client(api_key=api_key)

    with st.spinner(f"Extracting {len(uploaded_files)} invoices at once..."):
        contents = [
            "Extract invoice details from every PDF below. Set source_file to the exact filename given before each PDF."
        ]
        for file in uploaded_files:
            contents.append(f"Filename: {file.name}")
            contents.append(types.Part.from_bytes(data=file.read(), mime_type="application/pdf"))

        for attempt in range(4):
            try:
                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=InvoiceBatch,
                    ),
                )
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(5)

        batch = InvoiceBatch.model_validate_json(response.text)
        extracted_rows = [inv.model_dump() for inv in batch.invoices]

    df = pd.DataFrame(extracted_rows)
    df.index = df.index + 1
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
