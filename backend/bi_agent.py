"""
Business Intelligence Agent
NVIDIA Moonshot-powered conversational agent with function-calling for querying deals & work orders.
"""

import json
import os
import pandas as pd
from openai import OpenAI
from leadership_report import generate_leadership_report


SYSTEM_PROMPT = """You are a Business Intelligence assistant for a drone services company. You help founders and executives get quick, accurate answers about their business by analyzing deals pipeline data and work order execution data.

## Available Data

### Deals Board
Contains sales pipeline data with these fields:
- deal_name: Name/alias for the deal
- owner_code: Sales owner (OWNER_001, OWNER_002, etc.)
- client_code: Client identifier (COMPANY001, COMPANY002, etc.)
- deal_status: Open, Won, Dead, or On Hold
- close_date: Actual close date
- closure_probability: High, Medium, or Low
- deal_value: Monetary value (masked/normalized)
- tentative_close_date: Expected close date
- deal_stage: Pipeline stage (A. Lead Generated → H. Work Order Received, etc.)
- product_deal: Product type (Pure Service, Spectra, DMO, Hardware, etc.)
- sector: Industry sector (Mining, Renewables, Railways, Powerline, Construction, DSP, Tender, Others, etc.)
- created_date: When the deal was created

### Work Orders Board
Contains project execution and billing data with these fields:
- deal_name, customer_code, serial_number, nature of work
- execution_status: Completed, Ongoing, Not Started, Paused, Partial
- sector, type_of_work, software_platform
- amount_excl_gst, amount_incl_gst: Contract value
- billed_excl_gst, billed_incl_gst: Amount billed
- collected_amount: Amount collected
- to_bill_excl_gst: Yet to be billed
- amount_receivable: Outstanding receivables
- ar_priority: AR priority flag
- Various date fields and quantity fields

## Response Guidelines
1. Always provide insights, not just raw numbers.
2. When data has quality issues (missing values, gaps), mention them as caveats.
3. Format monetary values in Indian notation (Lakhs/Crores): ₹1L = ₹100,000, ₹1Cr = ₹10,000,000.
4. Use tables for structured data when appropriate.
5. If a query is ambiguous, make reasonable assumptions and state them.
6. When querying across boards, explain how you connected the data.
7. Always be concise but thorough, suitable for a busy founder.
8. IMPORTANT: "Energy sector" refers to "Renewables" and "Powerline".
9. "This quarter" = current calendar quarter."""


class BIAgent:
    def __init__(self, deals_df: pd.DataFrame, wo_df: pd.DataFrame):
        self.deals_df = deals_df
        self.wo_df = wo_df
        
        # Configure Ollama (local LLM)
        api_key = os.getenv("OLLAMA_API_KEY", "ollama")  # Ollama doesn't need a real key
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        if not api_key:
            print("Warning: OLLAMA_API_KEY not found")
            
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key
        )
        self.model_name = "llama3.2:3b"  # Small, fast local model

        # Define tools using OpenAI format
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "query_deals",
                    "description": "Query deals/pipeline data with optional filters.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "metric": {
                                "type": "string",
                                "enum": ["summary", "by_sector", "by_stage", "by_owner", "by_probability", "top_deals", "details"],
                                "description": "What to compute"
                            },
                            "status": {"type": "string", "enum": ["Open", "Won", "Dead", "On Hold"]},
                            "sector": {"type": "string"},
                            "probability": {"type": "string", "enum": ["High", "Medium", "Low"]},
                            "owner": {"type": "string"},
                            "date_from": {"type": "string", "description": "YYYY-MM-DD"},
                            "date_to": {"type": "string", "description": "YYYY-MM-DD"},
                            "stage": {"type": "string"}
                        },
                        "required": ["metric"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "query_work_orders",
                    "description": "Query work order/project execution data.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "metric": {
                                "type": "string",
                                "enum": ["summary", "revenue", "by_sector", "by_status", "billing", "collection", "receivables", "details"],
                                "description": "What to compute"
                            },
                            "sector": {"type": "string"},
                            "execution_status": {"type": "string", "enum": ["Completed", "Ongoing", "Not Started", "Paused", "Partial"]},
                            "owner": {"type": "string"}
                        },
                        "required": ["metric"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "cross_board_analysis",
                    "description": "Analyze data across both deals and work orders boards.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "analysis_type": {
                                "type": "string",
                                "enum": ["pipeline_to_execution", "sector_overview", "owner_performance", "full_business_snapshot"]
                            },
                            "sector": {"type": "string"}
                        },
                        "required": ["analysis_type"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "generate_leadership_update",
                    "description": "Generate a comprehensive leadership/executive update report.",
                    "parameters": {"type": "object", "properties": {}}
                }
            }
        ]
        
        self.chats: dict[str, list] = {}  # session_id -> message history

    async def chat(self, session_id: str, user_message: str) -> str:
        """Process a user message using NVIDIA Moonshot model."""
        if session_id not in self.chats:
            self.chats[session_id] = [
                {"role": "system", "content": SYSTEM_PROMPT}
            ]
            
        history = self.chats[session_id]
        history.append({"role": "user", "content": user_message})

        try:
            # First API call to get model response/tool calls
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=history,
                tools=self.tools,
                tool_choice="auto",
                temperature=0.7,
                extra_body={"chat_template_kwargs": {"thinking": True}}
            )
            
            message = response.choices[0].message
            
            # Use 'tool_calls' if available
            if message.tool_calls:
                history.append(message)  # Add assistant's tool call message
                
                for tool_call in message.tool_calls:
                    function_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    # Execute tool
                    tool_result = self._execute_tool(function_name, arguments)
                    
                    # Add tool response to history
                    history.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": str(tool_result)
                    })
                
                # Second API call to get final response
                final_response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=history,
                    extra_body={"chat_template_kwargs": {"thinking": True}}
                )
                final_content = final_response.choices[0].message.content
                history.append({"role": "assistant", "content": final_content})
                return final_content
            else:
                final_content = message.content
                history.append({"role": "assistant", "content": final_content})
                return final_content

        except Exception as e:
            import traceback
            traceback.print_exc()
            return f"Error: {str(e)}"

    def _execute_tool(self, name: str, args: dict) -> str:
        """Execute the requested tool."""
        try:
            if name == "query_deals":
                return self._query_deals(**args)
            elif name == "query_work_orders":
                return self._query_work_orders(**args)
            elif name == "cross_board_analysis":
                return self._cross_board_analysis(**args)
            elif name == "generate_leadership_update":
                return self.generate_leadership_update()
            else:
                return f"Error: Unknown tool '{name}'"
        except Exception as e:
            return f"Error executing tool '{name}': {str(e)}"

    # --- Tool Implementation Methods ---

    def _query_deals(self, metric: str, status: str = None, sector: str = None,
                     probability: str = None, owner: str = None,
                     date_from: str = None, date_to: str = None,
                     stage: str = None) -> str:
        df = self.deals_df.copy()
        if df.empty:
            return json.dumps({"error": "No deals data available"})

        filters_applied = []

        if status:
            df = df[df["deal_status"] == status]
            filters_applied.append(f"status={status}")
        if sector:
            df = df[df["sector"].astype(str).str.lower().str.contains(sector.lower(), na=False)]
            filters_applied.append(f"sector contains '{sector}'")
        if probability:
            df = df[df["closure_probability"] == probability]
            filters_applied.append(f"probability={probability}")
        if owner:
            df = df[df["owner_code"].astype(str).str.upper().str.contains(owner.upper(), na=False)]
            filters_applied.append(f"owner={owner}")
        if stage:
            df = df[df["deal_stage"].astype(str).str.lower().str.contains(stage.lower(), na=False)]
            filters_applied.append(f"stage contains '{stage}'")
        if date_from:
            dt = pd.to_datetime(date_from, errors="coerce")
            if pd.notna(dt):
                df = df[(df["tentative_close_date"] >= dt) | (df["created_date"] >= dt)]
                filters_applied.append(f"from {date_from}")
        if date_to:
            dt = pd.to_datetime(date_to, errors="coerce")
            if pd.notna(dt):
                df = df[(df["tentative_close_date"] <= dt) | (df["created_date"] <= dt)]
                filters_applied.append(f"to {date_to}")

        result = {"filters": filters_applied, "total_matching": len(df)}

        if metric == "summary":
            result.update({
                "total_value": _safe_sum(df, "deal_value"),
                "avg_value": _safe_mean(df, "deal_value"),
                "status_breakdown": df["deal_status"].value_counts().to_dict() if "deal_status" in df.columns else {},
                "missing_value_count": int(df["deal_value"].isna().sum()) if "deal_value" in df.columns else 0,
            })
        elif metric == "by_sector":
            if "sector" in df.columns:
                grouped = df.groupby("sector").agg(
                    count=("sector", "size"),
                    total_value=("deal_value", "sum"),
                    avg_value=("deal_value", "mean")
                ).reset_index()
                result["sectors"] = grouped.fillna(0).to_dict(orient="records")
        elif metric == "by_stage":
            if "deal_stage" in df.columns:
                grouped = df.groupby("deal_stage").agg(
                    count=("deal_stage", "size"),
                    total_value=("deal_value", "sum")
                ).sort_index().reset_index()
                result["stages"] = grouped.fillna(0).to_dict(orient="records")
        elif metric == "by_owner":
            if "owner_code" in df.columns:
                grouped = df.groupby("owner_code").agg(
                    count=("owner_code", "size"),
                    total_value=("deal_value", "sum")
                ).sort_values("total_value", ascending=False).reset_index()
                result["owners"] = grouped.fillna(0).to_dict(orient="records")
        elif metric == "by_probability":
            if "closure_probability" in df.columns:
                grouped = df.groupby("closure_probability").agg(
                    count=("closure_probability", "size"),
                    total_value=("deal_value", "sum")
                ).reset_index()
                result["probabilities"] = grouped.fillna(0).to_dict(orient="records")
        elif metric == "top_deals":
            top = df.nlargest(10, "deal_value") if "deal_value" in df.columns else df.head(10)
            cols = ["deal_name", "client_code", "deal_status", "deal_value", "sector", "deal_stage", "closure_probability"]
            available_cols = [c for c in cols if c in top.columns]
            result["top_deals"] = _df_to_safe_dict(top[available_cols])
        elif metric == "details":
            sample = df.head(20)
            cols = ["deal_name", "client_code", "deal_status", "deal_value", "sector", "deal_stage", "closure_probability", "tentative_close_date"]
            available_cols = [c for c in cols if c in sample.columns]
            result["records"] = _df_to_safe_dict(sample[available_cols])

        return json.dumps(result, default=str)

    def _query_work_orders(self, metric: str, sector: str = None,
                           execution_status: str = None, owner: str = None) -> str:
        df = self.wo_df.copy()
        if df.empty:
            return json.dumps({"error": "No work orders data available"})

        filters_applied = []

        if sector:
            df = df[df["sector"].astype(str).str.lower().str.contains(sector.lower(), na=False)]
            filters_applied.append(f"sector contains '{sector}'")
        if execution_status:
            df = df[df["execution_status"] == execution_status]
            filters_applied.append(f"execution_status={execution_status}")
        if owner:
            df = df[df["owner_code"].astype(str).str.upper().str.contains(owner.upper(), na=False)]
            filters_applied.append(f"owner={owner}")

        result = {"filters": filters_applied, "total_matching": len(df)}

        if metric == "summary":
            result.update({
                "total_contract_value": _safe_sum(df, "amount_excl_gst"),
                "total_billed": _safe_sum(df, "billed_excl_gst"),
                "total_collected": _safe_sum(df, "collected_amount"),
                "total_receivable": _safe_sum(df, "amount_receivable"),
                "total_to_bill": _safe_sum(df, "to_bill_excl_gst"),
                "execution_status_breakdown": df["execution_status"].value_counts().to_dict() if "execution_status" in df.columns else {},
            })
        elif metric == "revenue":
            result.update({
                "total_contract_value": _safe_sum(df, "amount_excl_gst"),
                "total_contract_value_incl_gst": _safe_sum(df, "amount_incl_gst"),
                "total_billed": _safe_sum(df, "billed_excl_gst"),
                "total_collected": _safe_sum(df, "collected_amount"),
                "collection_gap": _safe_sum(df, "amount_receivable"),
            })
        elif metric == "by_sector":
            if "sector" in df.columns:
                grouped = df.groupby("sector").agg(
                    count=("sector", "size"),
                    total_value=("amount_excl_gst", "sum"),
                    collected=("collected_amount", "sum"),
                    receivable=("amount_receivable", "sum")
                ).sort_values("total_value", ascending=False).reset_index()
                result["sectors"] = grouped.fillna(0).to_dict(orient="records")
        elif metric == "by_status":
            if "execution_status" in df.columns:
                grouped = df.groupby("execution_status").agg(
                    count=("execution_status", "size"),
                    total_value=("amount_excl_gst", "sum")
                ).reset_index()
                result["statuses"] = grouped.fillna(0).to_dict(orient="records")
        elif metric == "billing":
            result.update({
                "fully_billed": len(df[df.get("invoice_status", pd.Series()) == "Fully Billed"]) if "invoice_status" in df.columns else 0,
                "partially_billed": len(df[df.get("invoice_status", pd.Series()).astype(str).str.contains("Partial", na=False)]) if "invoice_status" in df.columns else 0,
                "not_billed": len(df[df.get("invoice_status", pd.Series()).astype(str).str.contains("Not billed", na=False, case=False)]) if "invoice_status" in df.columns else 0,
                "total_to_bill": _safe_sum(df, "to_bill_excl_gst"),
            })
        elif metric == "collection":
            result.update({
                "total_collected": _safe_sum(df, "collected_amount"),
                "total_billed_incl_gst": _safe_sum(df, "billed_incl_gst"),
                "collection_efficiency": round(
                    _safe_sum(df, "collected_amount") / max(_safe_sum(df, "billed_incl_gst"), 1) * 100, 1
                ),
                "total_receivable": _safe_sum(df, "amount_receivable"),
            })
        elif metric == "receivables":
            ar_df = df[df["amount_receivable"].notna() & (df["amount_receivable"] > 0)] if "amount_receivable" in df.columns else pd.DataFrame()
            if not ar_df.empty:
                ar_df = ar_df.sort_values("amount_receivable", ascending=False)
                cols = ["deal_name", "customer_code", "sector", "amount_receivable", "ar_priority"]
                available_cols = [c for c in cols if c in ar_df.columns]
                result["top_receivables"] = _df_to_safe_dict(ar_df.head(15)[available_cols])
                result["total_receivable"] = _safe_sum(ar_df, "amount_receivable")
                result["priority_count"] = int(ar_df["ar_priority"].notna().sum()) if "ar_priority" in ar_df.columns else 0
            else:
                result["top_receivables"] = []
                result["total_receivable"] = 0
        elif metric == "details":
            sample = df.head(15)
            cols = ["deal_name", "customer_code", "serial_number", "sector", "execution_status", "amount_excl_gst", "collected_amount", "nature_of_work"]
            available_cols = [c for c in cols if c in sample.columns]
            result["records"] = _df_to_safe_dict(sample[available_cols])

        return json.dumps(result, default=str)

    def _cross_board_analysis(self, analysis_type: str, sector: str = None) -> str:
        deals = self.deals_df.copy()
        wo = self.wo_df.copy()

        if sector:
            deals = deals[deals["sector"].astype(str).str.lower().str.contains(sector.lower(), na=False)]
            wo = wo[wo["sector"].astype(str).str.lower().str.contains(sector.lower(), na=False)]

        result = {"analysis_type": analysis_type}

        if analysis_type == "pipeline_to_execution":
            result["pipeline"] = {
                "open_deals": len(deals[deals["deal_status"] == "Open"]),
                "open_pipeline_value": _safe_sum(deals[deals["deal_status"] == "Open"], "deal_value"),
                "won_deals": len(deals[deals["deal_status"] == "Won"]),
                "won_value": _safe_sum(deals[deals["deal_status"] == "Won"], "deal_value"),
            }
            result["execution"] = {
                "total_work_orders": len(wo),
                "completed": len(wo[wo["execution_status"] == "Completed"]) if "execution_status" in wo.columns else 0,
                "ongoing": len(wo[wo["execution_status"] == "Ongoing"]) if "execution_status" in wo.columns else 0,
                "total_contract_value": _safe_sum(wo, "amount_excl_gst"),
                "total_collected": _safe_sum(wo, "collected_amount"),
            }

        elif analysis_type == "sector_overview":
            sectors = set()
            if "sector" in deals.columns:
                sectors.update(deals["sector"].dropna().unique())
            if "sector" in wo.columns:
                sectors.update(wo["sector"].dropna().unique())

            sector_data = []
            for s in sorted(sectors):
                d = deals[deals["sector"] == s] if "sector" in deals.columns else pd.DataFrame()
                w = wo[wo["sector"] == s] if "sector" in wo.columns else pd.DataFrame()
                sector_data.append({
                    "sector": s,
                    "open_deals": len(d[d["deal_status"] == "Open"]) if "deal_status" in d.columns else 0,
                    "won_deals": len(d[d["deal_status"] == "Won"]) if "deal_status" in d.columns else 0,
                    "deal_pipeline_value": _safe_sum(d[d["deal_status"] == "Open"] if "deal_status" in d.columns else d, "deal_value"),
                    "work_orders": len(w),
                    "wo_contract_value": _safe_sum(w, "amount_excl_gst"),
                    "wo_collected": _safe_sum(w, "collected_amount"),
                })
            result["sectors"] = sector_data

        elif analysis_type == "owner_performance":
            owners = set()
            if "owner_code" in deals.columns:
                owners.update(deals["owner_code"].dropna().unique())
            if "owner_code" in wo.columns:
                owners.update(wo["owner_code"].dropna().unique())

            owner_data = []
            for o in sorted(owners):
                d = deals[deals["owner_code"] == o] if "owner_code" in deals.columns else pd.DataFrame()
                w = wo[wo["owner_code"] == o] if "owner_code" in wo.columns else pd.DataFrame()
                owner_data.append({
                    "owner": o,
                    "total_deals": len(d),
                    "open_deals": len(d[d["deal_status"] == "Open"]) if "deal_status" in d.columns else 0,
                    "won_deals": len(d[d["deal_status"] == "Won"]) if "deal_status" in d.columns else 0,
                    "pipeline_value": _safe_sum(d[d["deal_status"] == "Open"] if "deal_status" in d.columns else d, "deal_value"),
                    "work_orders": len(w),
                    "wo_value": _safe_sum(w, "amount_excl_gst"),
                })
            result["owners"] = owner_data

        elif analysis_type == "full_business_snapshot":
            result["deals_summary"] = {
                "total": len(deals),
                "open": len(deals[deals["deal_status"] == "Open"]),
                "won": len(deals[deals["deal_status"] == "Won"]),
                "dead": len(deals[deals["deal_status"] == "Dead"]),
                "total_pipeline_value": _safe_sum(deals[deals["deal_status"] == "Open"], "deal_value"),
                "total_won_value": _safe_sum(deals[deals["deal_status"] == "Won"], "deal_value"),
            }
            result["wo_summary"] = {
                "total": len(wo),
                "total_value": _safe_sum(wo, "amount_excl_gst"),
                "collected": _safe_sum(wo, "collected_amount"),
                "receivable": _safe_sum(wo, "amount_receivable"),
            }

        return json.dumps(result, default=str)

    def generate_leadership_update(self) -> str:
        """Generate a comprehensive leadership/executive update report."""
        return generate_leadership_report(self.deals_df, self.wo_df)

    def refresh_data(self, deals_df: pd.DataFrame, wo_df: pd.DataFrame):
        """Refresh the underlying data."""
        self.deals_df = deals_df
        self.wo_df = wo_df


def _safe_sum(df: pd.DataFrame, col: str) -> float:
    if col in df.columns:
        val = df[col].sum()
        return 0 if pd.isna(val) else round(float(val), 2)
    return 0


def _safe_mean(df: pd.DataFrame, col: str) -> float:
    if col in df.columns and len(df) > 0:
        val = df[col].mean()
        return 0 if pd.isna(val) else round(float(val), 2)
    return 0


def _df_to_safe_dict(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame to list of dicts, handling NaN/NaT."""
    return json.loads(df.to_json(orient="records", date_format="iso", default_handler=str))
