"""
Monday.com GraphQL API Client
Handles authentication, board fetching, and column value parsing.
"""

import httpx
import os
import json
from typing import Optional


MONDAY_API_URL = "https://api.monday.com/v2"


class MondayClient:
    def __init__(self, api_token: Optional[str] = None):
        self.api_token = api_token or os.getenv("MONDAY_API_TOKEN", "")
        self.headers = {
            "Authorization": self.api_token,
            "Content-Type": "application/json",
            "API-Version": "2024-10"
        }

    async def _execute_query(self, query: str, variables: dict = None) -> dict:
        """Execute a GraphQL query against Monday.com API."""
        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                MONDAY_API_URL,
                json=payload,
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()

            if "errors" in data:
                raise Exception(f"Monday.com API error: {data['errors']}")
            return data.get("data", {})

    async def get_board_columns(self, board_id: str) -> list[dict]:
        """Get column definitions for a board."""
        query = """
        query ($boardId: [ID!]!) {
            boards(ids: $boardId) {
                columns {
                    id
                    title
                    type
                    settings_str
                }
            }
        }
        """
        data = await self._execute_query(query, {"boardId": [board_id]})
        boards = data.get("boards", [])
        if not boards:
            return []
        return boards[0].get("columns", [])

    async def fetch_board_items(self, board_id: str, limit: int = 500) -> list[dict]:
        """Fetch all items from a board using cursor-based pagination."""
        all_items = []
        cursor = None

        while True:
            if cursor is None:
                query = """
                query ($boardId: [ID!]!, $limit: Int!) {
                    boards(ids: $boardId) {
                        items_page(limit: $limit) {
                            cursor
                            items {
                                id
                                name
                                column_values {
                                    id
                                    type
                                    text
                                    value
                                }
                            }
                        }
                    }
                }
                """
                variables = {"boardId": [board_id], "limit": limit}
            else:
                query = """
                query ($cursor: String!, $limit: Int!) {
                    next_items_page(cursor: $cursor, limit: $limit) {
                        cursor
                        items {
                            id
                            name
                            column_values {
                                id
                                type
                                text
                                value
                            }
                        }
                    }
                }
                """
                variables = {"cursor": cursor, "limit": limit}

            data = await self._execute_query(query, variables)

            if cursor is None:
                boards = data.get("boards", [])
                if not boards:
                    break
                page = boards[0].get("items_page", {})
            else:
                page = data.get("next_items_page", {})

            items = page.get("items", [])
            all_items.extend(items)

            cursor = page.get("cursor")
            if not cursor or not items:
                break

        return all_items

    def parse_items_to_records(self, items: list[dict], columns: list[dict]) -> list[dict]:
        """Convert Monday.com items into flat dictionaries."""
        col_id_to_title = {c["id"]: c["title"] for c in columns}
        records = []

        for item in items:
            record = {"name": item.get("name", "")}
            for cv in item.get("column_values", []):
                col_title = col_id_to_title.get(cv["id"], cv["id"])
                text_val = cv.get("text", "")
                record[col_title] = text_val if text_val else None
            records.append(record)

        return records

    async def fetch_and_parse_board(self, board_id: str) -> list[dict]:
        """Fetch a board and return parsed records."""
        columns = await self.get_board_columns(board_id)
        items = await self.fetch_board_items(board_id)
        return self.parse_items_to_records(items, columns)

    def is_configured(self) -> bool:
        """Check if API token is set."""
        return bool(self.api_token) and self.api_token != "your_monday_api_token_here"
