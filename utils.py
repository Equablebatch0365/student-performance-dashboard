"""
utils.py
--------
Utility helpers for the Student Performance Dashboard.

Responsibilities:
    * Sample dataset generation (realistic ~1000 student records)
    * CSV loading with robust validation / error handling
    * Data cleaning helpers
    * Export helpers (CSV, Excel, PNG, PDF)

Keeping these concerns out of the GUI (dashboard.py) and analytics
(analytics.py) modules keeps the codebase modular and testable.
"""

import os
import random
import json
from datetime import datetime

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REQUIRED_COLUMNS = [
    "StudentID", "FirstName", "LastName", "Gender", "Grade", "Class",
    "Subject", "Mark", "Attendance", "Teacher", "Term", "AcademicYear",
    "Status",
]

SUBJECTS = [
    "Mathematics", "English", "Physical Science", "Life Sciences",
    "Geography", "History", "Accounting", "Business Studies",
    "Computer Applications Technology", "Life Orientation",
]

GRADES = ["8", "9", "10", "11", "12"]
CLASSES = ["A", "B", "C", "D"]
TEACHERS = [
    "Mr. Adams", "Mrs. Bennett", "Ms. Carter", "Mr. Daniels", "Mrs. Evans",
    "Mr. Foster", "Ms. Green", "Mrs. Harris", "Mr. Ibrahim", "Ms. Johnson",
]
TERMS = ["Term 1", "Term 2", "Term 3", "Term 4"]
ACADEMIC_YEARS = ["2024", "2025", "2026"]

FIRST_NAMES_M = [
    "Liam", "Noah", "James", "Benjamin", "Lucas", "Henry", "Alexander",
    "Daniel", "Michael", "Ethan", "Sipho", "Thabo", "Kagiso", "Mandla",
]
FIRST_NAMES_F = [
    "Olivia", "Emma", "Ava", "Sophia", "Isabella", "Mia", "Amelia",
    "Charlotte", "Grace", "Chloe", "Naledi", "Palesa", "Zanele", "Lerato",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Ndlovu", "Khumalo", "Dube", "Mokoena",
    "Van der Merwe", "Botha", "Pretorius", "Naidoo", "Govender", "Patel",
]


class DataValidationError(Exception):
    """Raised when a CSV file fails structural validation."""
    pass


# ---------------------------------------------------------------------------
# Sample dataset generation
# ---------------------------------------------------------------------------

def generate_sample_dataset(path: str, num_students: int = 1000, seed: int = 42) -> None:
    """
    Generate a realistic sample students.csv file.

    Each "student" may appear multiple times (once per subject) which
    mirrors how real school datasets are usually structured (long format).

    Args:
        path: destination CSV file path.
        num_students: approximate number of unique students to generate.
        seed: RNG seed for reproducibility.
    """
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    rows = []
    used_ids = set()

    for i in range(num_students):
        # Unique student id, e.g. STU10001
        student_id = f"STU{10000 + i}"
        used_ids.add(student_id)

        gender = rng.choice(["Male", "Female"])
        first_name = rng.choice(FIRST_NAMES_M if gender == "Male" else FIRST_NAMES_F)
        last_name = rng.choice(LAST_NAMES)
        grade = rng.choice(GRADES)
        cls = rng.choice(CLASSES)
        teacher = rng.choice(TEACHERS)
        term = rng.choice(TERMS)
        year = rng.choice(ACADEMIC_YEARS)

        # Base ability factor drives correlated marks across subjects
        ability = np_rng.normal(65, 15)
        attendance_base = np_rng.normal(85, 10)

        # Each student takes between 3 and 6 subjects
        num_subjects = rng.randint(3, 6)
        subjects = rng.sample(SUBJECTS, num_subjects)

        for subject in subjects:
            noise = np_rng.normal(0, 10)
            mark = ability + noise
            mark = float(np.clip(mark, 0, 100))

            attendance = attendance_base + np_rng.normal(0, 5)
            attendance = float(np.clip(attendance, 40, 100))

            status = "Pass" if mark >= 50 else "Fail"

            rows.append({
                "StudentID": student_id,
                "FirstName": first_name,
                "LastName": last_name,
                "Gender": gender,
                "Grade": grade,
                "Class": cls,
                "Subject": subject,
                "Mark": round(mark, 1),
                "Attendance": round(attendance, 1),
                "Teacher": teacher,
                "Term": term,
                "AcademicYear": year,
                "Status": status,
            })

    df = pd.DataFrame(rows, columns=REQUIRED_COLUMNS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)


# ---------------------------------------------------------------------------
# Loading & validation
# ---------------------------------------------------------------------------

def load_and_validate_csv(path: str):
    """
    Load a CSV file and validate/clean it.

    Returns:
        (dataframe, list_of_warnings)

    Raises:
        DataValidationError for unrecoverable problems (missing file,
        missing required columns, completely empty dataset).
    """
    warnings = []

    if not os.path.exists(path):
        raise DataValidationError(f"CSV file not found: {path}")

    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise DataValidationError("The CSV file is empty.")
    except Exception as exc:  # pragma: no cover - defensive
        raise DataValidationError(f"Could not read CSV file: {exc}")

    if df.empty:
        raise DataValidationError("The dataset contains no rows.")

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise DataValidationError(
            f"Missing required column(s): {', '.join(missing_cols)}"
        )

    # --- Duplicate ID + Subject combos (allow same student, multiple subjects) ---
    dup_mask = df.duplicated(subset=["StudentID", "Subject", "Term", "AcademicYear"])
    if dup_mask.any():
        warnings.append(f"Removed {int(dup_mask.sum())} duplicate record(s).")
        df = df[~dup_mask].copy()

    # --- Invalid marks ---
    df["Mark"] = pd.to_numeric(df["Mark"], errors="coerce")
    invalid_marks = df["Mark"].isna() | (df["Mark"] < 0) | (df["Mark"] > 100)
    if invalid_marks.any():
        warnings.append(f"Fixed {int(invalid_marks.sum())} invalid mark value(s).")
        df.loc[df["Mark"] < 0, "Mark"] = 0
        df.loc[df["Mark"] > 100, "Mark"] = 100
        df["Mark"] = df["Mark"].fillna(df["Mark"].median())

    # --- Invalid attendance ---
    df["Attendance"] = pd.to_numeric(df["Attendance"], errors="coerce")
    invalid_att = df["Attendance"].isna() | (df["Attendance"] < 0) | (df["Attendance"] > 100)
    if invalid_att.any():
        warnings.append(f"Fixed {int(invalid_att.sum())} invalid attendance value(s).")
        df.loc[df["Attendance"] < 0, "Attendance"] = 0
        df.loc[df["Attendance"] > 100, "Attendance"] = 100
        df["Attendance"] = df["Attendance"].fillna(df["Attendance"].median())

    # --- Missing text fields ---
    text_cols = ["FirstName", "LastName", "Gender", "Grade", "Class",
                 "Subject", "Teacher", "Term", "AcademicYear"]
    for col in text_cols:
        if df[col].isna().any():
            warnings.append(f"Filled missing values in '{col}'.")
            df[col] = df[col].fillna("Unknown")

    # --- Recompute Status consistently ---
    df["Status"] = np.where(df["Mark"] >= 50, "Pass", "Fail")

    df.reset_index(drop=True, inplace=True)
    return df, warnings


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------

def export_dataframe_to_csv(df, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)


def export_dataframe_to_excel(df, path: str, sheet_name: str = "Report") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
        worksheet = writer.sheets[sheet_name]
        for i, col in enumerate(df.columns, start=1):
            max_len = max(df[col].astype(str).map(len).max(), len(col)) + 2
            worksheet.column_dimensions[chr(64 + i) if i <= 26 else "A"].width = max_len


def export_figure_to_png(figure, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    figure.savefig(path, dpi=200, bbox_inches="tight", facecolor=figure.get_facecolor())


def export_pdf_report(summary: dict, figures: list, path: str) -> None:
    """
    Build a simple multi-page PDF report containing a KPI summary page
    followed by the supplied matplotlib figures. Uses matplotlib's
    PdfPages backend so no extra third-party dependency is required.
    """
    from matplotlib.backends.backend_pdf import PdfPages
    import matplotlib.pyplot as plt

    os.makedirs(os.path.dirname(path), exist_ok=True)

    with PdfPages(path) as pdf:
        # --- Title / summary page ---
        fig = plt.figure(figsize=(8.27, 11.69))  # A4
        fig.suptitle("Student Performance Report", fontsize=20, fontweight="bold", y=0.95)
        fig.text(0.1, 0.90, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                  fontsize=10, color="#555555")

        y = 0.82
        fig.text(0.1, y, "Key Performance Indicators", fontsize=14, fontweight="bold")
        y -= 0.04
        for label, value in summary.items():
            fig.text(0.12, y, f"{label}:", fontsize=11, fontweight="bold")
            fig.text(0.55, y, f"{value}", fontsize=11)
            y -= 0.035

        pdf.savefig(fig)
        plt.close(fig)

        # --- Chart pages ---
        for figure in figures:
            pdf.savefig(figure)


# ---------------------------------------------------------------------------
# View-state persistence (remembers filters / toggles between sessions)
# ---------------------------------------------------------------------------

def load_view_state(path: str) -> dict:
    """
    Load the last-used dashboard view state (filters, toggles, page size).

    Returns an empty dict if the file doesn't exist or is corrupt/unreadable
    -- callers should simply fall back to defaults in that case.
    """
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}


def save_view_state(path: str, state: dict) -> None:
    """
    Persist the current dashboard view state to disk as JSON.

    Best-effort: a failure here (e.g. read-only disk) should never crash
    the app, so errors are silently ignored.
    """
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
    except OSError:
        pass
