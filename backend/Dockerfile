FROM python:3.11-slim

WORKDIR /app

# Copy CSV data files
COPY Deal_funnel_Data.csv .
COPY Work_Order_Tracker_Data.csv .

# Copy backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
