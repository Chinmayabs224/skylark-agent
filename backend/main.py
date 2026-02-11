"""
FastAPI Application Entry Point
Serves the BI Agent API with Monday.com integration and CSV fallback.
"""

import os
import sys
import logging
from pathlib import Path
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from monday_client import MondayClient
from data_normalizer import (
    load_csv_fallback,
    clean_deals_data,
    clean_work_orders_data,
    get_data_quality_report,
)
from bi_agent import BIAgent

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global state
deals_df = pd.DataFrame()
wo_df = pd.DataFrame()
agent: BIAgent = None
monday = MondayClient()

# CSV fallback paths
BACKEND_DIR = Path(__file__).parent
PROJECT_ROOT = BACKEND_DIR.parent
DEALS_CSV = PROJECT_ROOT / "Deal_funnel_Data.csv"
WORK_ORDERS_CSV = PROJECT_ROOT / "Work_Order_Tracker_Data.csv"


async def load_data():
    """Load data from Monday.com or fall back to CSV files."""
    global deals_df, wo_df, agent

    deals_board_id = os.getenv("DEALS_BOARD_ID", "")
    wo_board_id = os.getenv("WORK_ORDERS_BOARD_ID", "")

    # Try Monday.com first
    if monday.is_configured() and deals_board_id and wo_board_id:
        try:
            logger.info("Loading data from Monday.com...")
            deals_records = await monday.fetch_and_parse_board(deals_board_id)
            wo_records = await monday.fetch_and_parse_board(wo_board_id)

            deals_df = clean_deals_data(deals_records)
            wo_df = clean_work_orders_data(wo_records)
            logger.info(f"Loaded {len(deals_df)} deals and {len(wo_df)} work orders from Monday.com")
        except Exception as e:
            logger.warning(f"Monday.com fetch failed: {e}. Falling back to CSV.")
            _load_from_csv()
    else:
        logger.info("Monday.com not configured. Loading from CSV fallback.")
        _load_from_csv()

    # Initialize agent
    agent = BIAgent(deals_df, wo_df)
    logger.info("BI Agent initialized successfully.")


def _load_from_csv():
    """Load data from local CSV files."""
    global deals_df, wo_df

    if DEALS_CSV.exists():
        raw = load_csv_fallback(str(DEALS_CSV))
        # The CSV has column headers in first row
        deals_df = clean_deals_data(raw.to_dict(orient="records"))
        logger.info(f"Loaded {len(deals_df)} deals from CSV")
    else:
        logger.warning(f"Deals CSV not found at {DEALS_CSV}")

    if WORK_ORDERS_CSV.exists():
        raw = load_csv_fallback(str(WORK_ORDERS_CSV))
        # Work orders CSV has empty first row, headers in second row
        # pandas reads first non-empty row as header by default
        # We need to handle the blank first row
        if raw.columns[0] == "" or str(raw.columns[0]).strip() == "":
            # First row was blank, real headers are in second row
            raw.columns = raw.iloc[0].values
            raw = raw.iloc[1:].reset_index(drop=True)
        wo_df = clean_work_orders_data(raw.to_dict(orient="records"))
        logger.info(f"Loaded {len(wo_df)} work orders from CSV")
    else:
        logger.warning(f"Work Orders CSV not found at {WORK_ORDERS_CSV}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    await load_data()
    yield
    logger.info("Shutting down...")


# Create app
app = FastAPI(
    title="Monday.com BI Agent API",
    description="Business Intelligence Agent for querying deals and work order data",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request/Response Models ---

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    response: str
    session_id: str


class HealthResponse(BaseModel):
    status: str
    monday_configured: bool
    deals_loaded: int
    work_orders_loaded: int
    bedrock_configured: bool


# --- Routes ---

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check and data status."""
    return HealthResponse(
        status="ok",
        monday_configured=monday.is_configured(),
        deals_loaded=len(deals_df),
        work_orders_loaded=len(wo_df),
        bedrock_configured=bool(os.getenv("BEDROCK_API_KEY")),
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message to the BI agent."""
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized. Data may still be loading.")

    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    response = await agent.chat(request.session_id, request.message)
    return ChatResponse(response=response, session_id=request.session_id)


@app.get("/data/quality")
async def data_quality():
    """Get data quality report."""
    return get_data_quality_report(deals_df, wo_df)


@app.post("/data/refresh")
async def refresh_data():
    """Refresh data from Monday.com or CSV."""
    try:
        await load_data()
        return {"status": "refreshed", "deals": len(deals_df), "work_orders": len(wo_df)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Refresh failed: {str(e)}")


@app.get("/data/summary")
async def data_summary():
    """Quick summary of loaded data."""
    result = {
        "source": "monday.com" if monday.is_configured() else "csv_fallback",
        "deals": {
            "total": len(deals_df),
            "columns": list(deals_df.columns) if not deals_df.empty else [],
        },
        "work_orders": {
            "total": len(wo_df),
            "columns": list(wo_df.columns) if not wo_df.empty else [],
        },
    }

    if not deals_df.empty and "deal_status" in deals_df.columns:
        result["deals"]["status_breakdown"] = deals_df["deal_status"].value_counts().to_dict()

    if not deals_df.empty and "sector" in deals_df.columns:
        result["deals"]["sectors"] = sorted(deals_df["sector"].dropna().unique().tolist())

    if not wo_df.empty and "execution_status" in wo_df.columns:
        result["work_orders"]["status_breakdown"] = wo_df["execution_status"].value_counts().to_dict()

    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
