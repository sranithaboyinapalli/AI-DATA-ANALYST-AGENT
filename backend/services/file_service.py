import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

# BASE_DIR = Path(__file__).resolve().parent.parent
# UPLOAD_DIR = BASE_DIR / "uploads"
BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = Path(
    os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads"))
).resolve()
ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def get_max_upload_mb() -> int:
    try:
        return max(1, int(os.getenv("MAX_UPLOAD_MB", "20")))
    except ValueError:
        return 20


def ensure_upload_dir() -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return UPLOAD_DIR


def safe_resolve_upload_path(file_path: str) -> Path:
    """Resolve a stored file path and verify it stays strictly inside UPLOAD_DIR."""
    upload_root = ensure_upload_dir().resolve()
    candidate = Path(file_path).resolve()
    if upload_root not in candidate.parents and candidate != upload_root:
        raise ValueError("Invalid dataset file path.")
    if not candidate.exists():
        raise FileNotFoundError("Dataset file was not found on disk.")
    return candidate


def _clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column headers so blank or duplicate names don't break analysis."""
    cleaned = []
    seen = {}
    for idx, col in enumerate(df.columns):
        name = str(col).strip()
        if not name or name.lower().startswith("unnamed:"):
            name = f"Column_{idx + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        cleaned.append(name)
    df = df.copy()
    df.columns = cleaned
    return df


def read_dataframe_from_path(file_path: Path) -> pd.DataFrame:
    """Load a CSV or Excel file from disk into a Pandas DataFrame."""
    ext = file_path.suffix.lower()
    if ext == ".csv":
        last_error = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                df = pd.read_csv(file_path, encoding=encoding)
                return _clean_column_names(df)
            except UnicodeDecodeError as exc:
                last_error = exc
            except pd.errors.EmptyDataError as exc:
                raise ValueError("The uploaded CSV file is empty.") from exc
            except Exception as exc:
                raise ValueError(f"Could not parse CSV file: {exc}") from exc
        raise ValueError(f"Could not decode CSV file encoding: {last_error}")

    if ext == ".xlsx":
        try:
            df = pd.read_excel(file_path, engine="openpyxl")
            return _clean_column_names(df)
        except Exception as exc:
            raise ValueError(f"Could not parse Excel (.xlsx) file: {exc}") from exc

    if ext == ".xls":
        try:
            df = pd.read_excel(file_path, engine="xlrd")
            return _clean_column_names(df)
        except Exception as exc:
            raise ValueError(f"Could not parse legacy Excel (.xls) file: {exc}") from exc

    raise ValueError("Unsupported file format. Please upload .csv, .xlsx, or .xls.")


def save_and_validate_upload(original_filename: str, raw_bytes: bytes) -> Tuple[Path, pd.DataFrame]:
    """Validate file size/extension, store safely with a UUID name, and load DataFrame."""
    if not original_filename:
        raise ValueError("Missing filename.")

    ext = Path(original_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Allowed formats: .csv, .xlsx, .xls.")

    if not raw_bytes:
        raise ValueError("The uploaded file is empty (0 bytes).")

    max_bytes = get_max_upload_mb() * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise ValueError(f"File exceeds the {get_max_upload_mb()} MB size limit.")

    ensure_upload_dir()
    safe_name = f"{uuid.uuid4().hex}{ext}"
    destination = (UPLOAD_DIR / safe_name).resolve()
    destination.write_bytes(raw_bytes)

    try:
        df = read_dataframe_from_path(destination)
        if df.empty or len(df.columns) == 0:
            raise ValueError("The dataset has no data rows or columns.")
        return destination, df
    except Exception:
        if destination.exists():
            destination.unlink()
        raise


def to_python_value(val: Any) -> Any:
    """Convert Pandas/NumPy values into clean JSON-serializable Python values."""
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        if np.isnan(val) or np.isinf(val):
            return None
        return round(float(val), 4)
    if isinstance(val, (pd.Timestamp,)):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, float):
        return round(val, 4)
    return val


def _detect_logical_type(series: pd.Series) -> str:
    """Classify a column as numeric, datetime, or categorical."""
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    non_null = series.dropna().astype(str).str.strip()
    if non_null.empty:
        return "categorical"

    sample = non_null.head(50)
    # Do not treat pure numeric strings as dates
    numeric_attempt = pd.to_numeric(sample, errors="coerce")
    if numeric_attempt.notna().mean() >= 0.8:
        return "categorical"

    try:
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    except TypeError:
        parsed = pd.to_datetime(sample, errors="coerce")

    if parsed.notna().mean() >= 0.8:
        return "datetime"

    return "categorical"


def is_groupable_category(col: Dict[str, Any], total_rows: int) -> bool:
    """Return True if a categorical column has repeating values (skipping unique IDs)."""
    if col.get("logical_type") != "categorical":
        return False
    unique_count = col.get("unique_count", 0)
    if unique_count < 2 or unique_count > 50:
        return False
    name_lower = col["name"].strip().lower()
    if name_lower == "id" or name_lower.endswith(" id") or name_lower.endswith("_id"):
        return False
    if total_rows > 3 and unique_count >= total_rows:
        return False
    return True


def build_suggested_questions(columns: List[Dict[str, Any]], total_rows: int = 0) -> List[str]:
    """Generate helpful starter questions tailored to the dataset's actual columns."""
    numeric_cols = [c["name"] for c in columns if c["logical_type"] == "numeric"]
    cat_cols = [c["name"] for c in columns if is_groupable_category(c, total_rows)]
    date_cols = [c["name"] for c in columns if c["logical_type"] == "datetime"]

    suggestions: List[str] = []
    if cat_cols and numeric_cols:
        suggestions.append(f"Which {cat_cols[0]} generated the highest {numeric_cols[0]}?")
        suggestions.append(f"Show the top 5 {cat_cols[0]} by {numeric_cols[0]}.")
    if len(cat_cols) > 1 and numeric_cols:
        suggestions.append(f"Which {cat_cols[1]} has the lowest {numeric_cols[0]}?")
    if date_cols and numeric_cols:
        suggestions.append(f"What is the monthly trend of {numeric_cols[0]} using {date_cols[0]}?")
    if numeric_cols:
        suggestions.append(f"What is the average {numeric_cols[0]}?")
        suggestions.append(f"Are there any unusual spikes or anomalies in {numeric_cols[0]}?")
    suggestions.append("Find missing values and duplicate rows in the dataset.")

    # Return up to 6 unique suggestions
    deduped = []
    for q in suggestions:
        if q not in deduped:
            deduped.append(q)
    return deduped[:6]


def inspect_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """Extract row/column counts, column metadata, missing/duplicate stats, and 10-row preview."""
    columns_info: List[Dict[str, Any]] = []
    total_missing = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())

    for col_name in df.columns:
        series = df[col_name]
        logical_type = _detect_logical_type(series)
        missing_count = int(series.isna().sum())
        unique_count = int(series.nunique(dropna=True))

        sample_vals = [
            str(to_python_value(v))
            for v in series.dropna().unique()[:5]
            if to_python_value(v) is not None
        ]

        columns_info.append(
            {
                "name": col_name,
                "dtype": str(series.dtype),
                "logical_type": logical_type,
                "missing_count": missing_count,
                "unique_count": unique_count,
                "sample_values": sample_vals,
            }
        )

    preview_df = df.head(10)
    preview_rows: List[Dict[str, Any]] = []
    for _, row in preview_df.iterrows():
        preview_rows.append({col: to_python_value(row[col]) for col in df.columns})

    suggested_questions = build_suggested_questions(columns_info, len(df))

    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "total_missing_values": total_missing,
        "duplicate_rows": duplicate_rows,
        "columns": columns_info,
        "preview": preview_rows,
        "suggested_questions": suggested_questions,
    }


def delete_uploaded_file(file_path: str) -> None:
    """Safely remove an uploaded file from uploads/ if it exists."""
    try:
        resolved = safe_resolve_upload_path(file_path)
        if resolved.exists():
            resolved.unlink()
    except (ValueError, FileNotFoundError):
        pass
