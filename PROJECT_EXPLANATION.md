# Project Explanation — AI Data Analyst Agent (Study & Interview Guide)

This guide explains how every part of **AI Data Analyst Agent** works under the hood in clear, beginner-friendly language so you can confidently explain the architecture, data flow, and engineering trade-offs in technical interviews.

---

## 1. High-Level Idea: Why Not Just Send the CSV to Gemini?

If you paste a spreadsheet directly into a regular LLM chat:
1. **Token Limits:** Real datasets have thousands of rows — sending all rows is slow, expensive, or hits context limits.
2. **Math Hallucinations:** Language models predict text tokens; they frequently miscalculate sums, averages, or groupings.
3. **Security Risk (`eval` / `exec`):** Letting an LLM write arbitrary Python or SQL and executing it directly on your server can allow destructive commands or data leaks.

**Our Solution (Plan → Validate → Execute → Explain):**
Gemini acts only as the **translator and narrator**, while **Python + Pandas** performs 100% of the actual math using a strict whitelist of safe functions.

---

## 2. How Frontend and Backend Communicate

- **Frontend (`frontend/src/services/api.js`):** Uses **Axios** to send HTTP requests (`/api/datasets/upload`, `/api/analysis/ask`, `/api/history`, etc.).
- **Vite Dev Proxy (`frontend/vite.config.js`):** In local development, React runs on port `5173` and FastAPI runs on port `8000`. Vite forwards `/api/*` requests to `http://127.0.0.1:8000` so everything feels like one origin.
- **CORS (`backend/main.py`):** In production (Vercel frontend talking to Render backend), FastAPI's `CORSMiddleware` explicitly allows only the origins listed in `CORS_ORIGINS`.
- **Pydantic Validation (`backend/schemas.py`):** FastAPI automatically validates incoming JSON bodies against Pydantic models (`AskQuestionRequest`, `ForecastRequest`) and rejects malformed inputs with HTTP `422` before any analysis runs.

---

## 3. How File Uploads Work (`backend/services/file_service.py`)

When you drop a file in `FileUpload.jsx`:
1. **Client-Side Pre-Check:** React checks the extension (`.csv`, `.xlsx`, `.xls`), ensures size `> 0` and `<= 20 MB`, and sends `multipart/form-data` to `POST /api/datasets/upload`.
2. **Backend Validation & Safe Storage (`save_and_validate_upload`):**
   - Re-checks file extension and byte size on the server (never trust client validation alone!).
   - Generates a random UUID filename (e.g., `8f3c...csv`) inside `backend/uploads/` so malicious filenames like `../../secrets.txt` can never cause path traversal.
   - `safe_resolve_upload_path()` verifies on every read that the resolved path stays strictly inside `UPLOAD_DIR`.
3. **Pandas Parsing & Inspection (`read_dataframe_from_path`, `inspect_dataframe`):**
   - Reads CSV (trying `utf-8-sig`, `utf-8`, then `latin-1`) or Excel (`openpyxl` for `.xlsx`, `xlrd` for `.xls`).
   - Rejects empty files or files with zero data rows.
   - Normalizes blank/duplicate column headers.
   - Classifies each column as `numeric`, `datetime`, or `categorical` (`_detect_logical_type` checks numeric columns first and avoids misclassifying numeric IDs as dates).
   - Computes total rows, column count, missing values per column, duplicate rows, and the first 10 rows converted into JSON-safe Python primitives (`to_python_value` turns `NaN` into `None`).
   - Generates tailored starter questions (`build_suggested_questions`), skipping unique ID columns like `Order ID` (`is_groupable_category`).

---

## 4. How Gemini Understands Questions (`backend/services/ai_service.py`)

When the user asks *"Which product generated the highest revenue?"*:
1. **Metadata-Only Prompt (`_format_dataset_metadata`):** We send Gemini **only** the file name, row count, column names, logical types, missing counts, and up to 5 sample values per column — never the full raw dataset.
2. **Structured Output (`response_mime_type="application/json"` + `response_schema=GeminiPlanSchema`):** Using the official `google-genai` SDK (`client.models.generate_content`), Gemini is forced to return JSON matching our Pydantic schema `GeminiPlanSchema`:
   ```json
   {
     "is_supported": true,
     "operation": "group_and_aggregate",
     "group_by": "Product Name",
     "target_column": "Sales Amount",
     "aggregation": "sum",
     "sort_order": "descending",
     "limit": 1,
     "chart_type": "bar"
   }
   ```
3. **Unsupported Questions:** If the user asks something impossible from the dataset (e.g., *"What is the profit margin?"* when there is no cost/profit column), Gemini sets `is_supported: false` with a clear `unsupported_reason`, and the backend responds honestly without running fake calculations.

---

## 5. How the AI Agent Validates & Executes Operations (`validate_plan_against_columns` + `data_analysis.py`)

1. **Plan Validation (`validate_plan_against_columns`):**
   - Checks that `target_column`, `group_by`, `date_column`, and every `filter.column` exist in the dataset (normalizing casing cleanly).
   - Ensures math operations like `sum`, `mean`, `median`, `min`, `max`, and `anomaly_detection` only target `numeric` columns.
   - Ensures `limit` is bounded between `1` and `50`.
   - **Self-Repair Retry:** If validation fails (for example, Gemini wrote `"Product"` instead of `"Product Name"`), `generate_and_validate_plan` sends the exact error back to Gemini **once** so it can correct the plan.
2. **Deterministic Pandas Execution (`execute_analysis_plan`):**
   - First applies any safe filters (`_apply_filters` supporting `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `contains`).
   - Dispatches `plan.operation` to one of 8 pure Python functions:
     - `run_metric_aggregation`: single `sum`, `mean`, `count`, `min`, `max`, `median`
     - `run_group_and_aggregate`: `df.groupby(...)` + top N / bottom N sorting
     - `run_date_trend`: parses timestamps and groups by `day`, `month`, `quarter`, or `year`
     - `run_filter_records`: filtered/sorted row preview
     - `run_missing_values_analysis`: `df.isna().sum()` audit per column
     - `run_duplicate_analysis`: `df.duplicated()` check
     - `run_anomaly_detection`: flags rows outside 2.0 standard deviations (Z-score) or `1.5 * IQR`
     - `run_summary_statistics`: count, mean, min, median, max across numeric columns
   - **Zero `eval()`, zero `exec()`, zero LLM-generated SQL.**

---

## 6. How Explanations & Charts Are Produced

1. **Grounded Explanation (`generate_explanation`):**
   - Only the real `kpis`, `method`, and top 20 `table_rows` calculated by Pandas are sent to Gemini with `GeminiExplanationSchema` (`short_answer`, `explanation`, `findings`).
   - The system prompt strictly forbids inventing numbers not present in the JSON.
   - If Gemini hits a transient error during explanation after Pandas already computed the result, the backend still returns the exact Pandas KPIs and table with a deterministic fallback message.
2. **Smart Chart Selection (`chart_service.py` + `ChartDisplay.jsx`):**
   - `build_chart_payload` maps calculated rows into `{ label, value }` points for Recharts (`BarChart`, `LineChart`, `PieChart`, or `forecast`).
   - Single scalar answers (`metric_aggregation`) get `chart.type = "none"` so no meaningless chart is shown.
   - Pie charts with more than 8 categories automatically switch to bar charts for readability.

---

## 7. How SQLite Stores Data (`backend/models.py`)

Three clean tables managed with SQLAlchemy:
1. **`datasets`:** Stores `id`, `file_name`, `file_path`, `row_count`, `column_count`, `total_missing_values`, `duplicate_rows`, `columns_json`, `suggested_questions_json`, and `upload_date`.
2. **`analysis_history`:** Stores `id`, `dataset_id` (foreign key with cascade delete), `user_question`, `short_answer`, `result_json` (the full structured response so clicking **View** in History restores the exact KPIs, table, and chart), and `created_at`.
3. **`conversation_messages`:** Stores `id`, `dataset_id` (foreign key), `role` (`user`/`assistant`), `message`, and `plan_json`.

---

## 8. How Conversational Follow-Ups Work (With Isolation)

Suppose on Dataset #1 you ask:
1. *"Which product generated the highest sales?"* → Pandas returns `Laptop Pro 15`. We save the turn in `conversation_messages` with `dataset_id = 1`.
2. Next you ask: *"What about its monthly performance?"* → `analysis_routes.py` loads only the last 10 `ConversationMessage` rows where `dataset_id == 1`. Gemini sees the previous turn and emits a `date_trend` plan with filter `Product Name eq "Laptop Pro 15"`.
3. If you switch to Dataset #2, its `conversation_messages` query filters by `dataset_id == 2`, guaranteeing **zero context leakage** between datasets.

---

## 9. How Insights, Forecasting, and PDF Reports Work

- **Automated Insights (`generate_dataset_insights`):** Runs deterministic Pandas checks on the uploaded file (top performer, lowest segment, monthly peak/largest % shift, missing/duplicate audit) — no LLM calls needed.
- **Forecasting (`run_linear_forecast`):** Groups historical values by month, requires at least 3 months, fits a straight trend line with `numpy.polyfit(x, y, 1)`, and projects `periods` future months clearly labeled as estimates.
- **PDF Export (`report_service.py`):** Uses **ReportLab** (`SimpleDocTemplate`, `Table`, `Paragraph`, `VerticalBarChart`) in memory (`io.BytesIO`) to build a multi-section PDF with dataset summary, insights, saved Q&A results, and bar charts, escaping XML special characters (`&`, `<`, `>`) safely.

---

## 10. Key Interview Talking Points

- **Why structured JSON + function dispatch instead of LLM-generated Python/SQL?**
  *Security, reliability, and determinism.* An LLM cannot hallucinate math or run unsafe code when it only outputs a validated Pydantic schema mapped to unit-tested Pandas functions.
- **How do you keep the Gemini API key secure?**
  Stored strictly in `backend/.env` loaded via `python-dotenv`, never sent to React or included in error messages.
- **What changes for production scaling?**
  Replace local SQLite (`app.db`) with PostgreSQL via `DATABASE_URL`, store uploaded files in S3/object storage instead of local disk, and add rate-limiting/auth middleware in FastAPI.
