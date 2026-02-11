# Monday.com Business Intelligence Agent

AI-powered conversational agent that connects to Monday.com boards containing deals pipeline and work order data, providing founder-level business intelligence through natural language queries.

![Architecture Diagram](docs/architecture.png)

## Architecture Overview

```
┌─────────────────────┐     REST API     ┌──────────────────────┐     GraphQL     ┌─────────────┐
│   Next.js Frontend  │ ◄──────────────► │  Python FastAPI      │ ◄─────────────► │ Monday.com  │
│   (Chat Interface)  │                  │  Backend             │                 │ API v2      │
│                     │                  │                      │                 └─────────────┘
│  • React + Tailwind │                  │  • BI Agent (OpenAI) │
│  • Markdown render  │                  │  • Data Normalizer   │     ┌─────────────┐
│  • Session mgmt     │                  │  • Monday.com Client │ ◄──►│ OpenAI API  │
└─────────────────────┘                  │  • Leadership Report │     │ GPT-4o-mini │
                                         └──────────────────────┘     └─────────────┘
```

### Core Components

| Component | File | Purpose |
|-----------|------|---------|
| **FastAPI App** | `backend/main.py` | API server with CORS, health checks, chat endpoint |
| **Monday.com Client** | `backend/monday_client.py` | GraphQL client with cursor pagination |
| **Data Normalizer** | `backend/data_normalizer.py` | Cleans messy data (duplicate headers, #VALUE!, mixed formats) |
| **BI Agent** | `backend/bi_agent.py` | OpenAI function-calling agent with 4 tools |
| **Leadership Report** | `backend/leadership_report.py` | Generates executive summaries |
| **Chat UI** | `frontend/app/page.tsx` | Conversational interface with suggested queries |

### How it Works

1. **User sends a question** → Frontend sends to `/chat` endpoint
2. **Agent interprets** → OpenAI analyzes the question and selects appropriate tool(s)
3. **Tools execute** → `query_deals`, `query_work_orders`, `cross_board_analysis`, or `generate_leadership_update`
4. **Data queried** → Monday.com API fetched (or CSV fallback), cleaned, filtered
5. **Response generated** → OpenAI formats insights with tables, caveats, and recommendations
6. **Rendered** → Frontend displays Markdown with tables, lists, and highlights

## Setup Instructions

### Prerequisites

- Python 3.10+
- Node.js 18+
- Monday.com account with API token
- OpenAI API key

### 1. Monday.com Board Setup

1. Log in to [monday.com](https://monday.com)
2. Create a new workspace or use existing
3. **Import Deal Funnel**:
   - Click "+" → "Import data" → Upload `Deal_funnel_Data.csv`
   - Name the board: **"Deals"**
   - Note the **Board ID** from the URL: `monday.com/boards/{BOARD_ID}`
4. **Import Work Orders**:
   - Click "+" → "Import data" → Upload `Work_Order_Tracker_Data.csv`
   - Name the board: **"Work Orders"**
   - Note the **Board ID**
5. **Get API Token**:
   - Go to your avatar → Administration → Connections → API
   - Copy your personal API token

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env with your keys:
#   MONDAY_API_TOKEN=your_token
#   OPENAI_API_KEY=your_key
#   DEALS_BOARD_ID=your_board_id
#   WORK_ORDERS_BOARD_ID=your_board_id

# Start server
uvicorn main:app --reload --port 8000
```

The backend supports **CSV fallback** — if Monday.com is not configured, it reads from the CSV files directly.

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### 4. Verify

- Visit `http://localhost:8000/health` to check backend status
- Visit `http://localhost:8000/data/summary` to see loaded data
- Open `http://localhost:3000` and try: *"How's our pipeline looking?"*

## Sample Queries

| Query | What it does |
|-------|-------------|
| "How's our pipeline looking for energy sector this quarter?" | Filters deals by Renewables/Powerline sector, current quarter |
| "What's the total revenue from mining work orders?" | Aggregates work order amounts for Mining sector |
| "Show me deals with high closure probability" | Lists high-probability open deals sorted by value |
| "Generate a leadership update" | Produces full executive summary report |
| "Which owners have the most active deals?" | Groups deals by owner code |
| "What's our collection efficiency?" | Calculates collected vs billed ratio |
| "Show deals in the proposal stage" | Filters by deal stage |

## Data Resilience

The agent handles real-world data mess:

- **Duplicate header rows** in Deal Funnel CSV (rows 52, 181) → Automatically detected and removed
- **Missing values** → Reported as caveats in responses
- **`#VALUE!` errors** in Work Orders → Parsed as null
- **Mixed quantity formats** (`"50 HA"`, `"4225"`, `"NA"`) → Numeric extraction with regex
- **Inconsistent dates** → Flexible date parser with `format="mixed"`
- **Empty/blank records** → Filtered out during normalization

## Project Structure

```
skylark/
├── backend/
│   ├── main.py                 # FastAPI application
│   ├── monday_client.py        # Monday.com GraphQL client
│   ├── data_normalizer.py      # Data cleaning & normalization
│   ├── bi_agent.py             # OpenAI BI agent with tools
│   ├── leadership_report.py    # Executive report generator
│   ├── requirements.txt        # Python dependencies
│   ├── .env.example            # Environment template
│   └── Dockerfile              # Backend containerization
├── frontend/
│   ├── app/
│   │   ├── page.tsx            # Main chat page
│   │   ├── layout.tsx          # Root layout
│   │   └── globals.css         # Design system
│   ├── components/
│   │   ├── ChatMessage.tsx     # Message bubble with markdown
│   │   ├── ChatInput.tsx       # Input with suggestions
│   │   └── StatusBar.tsx       # Connection status
│   └── .env.local              # Frontend config
├── Deal_funnel_Data.csv        # Sample deals data
├── Work_Order_Tracker_Data.csv # Sample work orders data
├── DECISION_LOG.md             # Design decisions & trade-offs
└── README.md                   # This file
```
