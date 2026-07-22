"""
analytics.py
------------
Pure analytics / calculation engine for the Student Performance Dashboard.

This module has NO Tkinter or Matplotlib GUI code in it. It is completely
separate from presentation logic (dashboard.py) so it can be reused,
unit tested, or plugged into a different front-end entirely.
"""

import numpy as np
import pandas as pd


class StudentAnalytics:
    """
    Wraps a (filtered) student DataFrame and exposes reusable analytical
    methods used throughout the dashboard: KPIs, aggregations, and
    tabular summaries feeding the charts.
    """

    PASS_MARK = 50
    DISTINCTION_MARK = 75
    AT_RISK_MARK = 40
    AT_RISK_ATTENDANCE = 60

    def __init__(self, dataframe: pd.DataFrame):
        self.df = dataframe

    # ------------------------------------------------------------------
    # Core KPIs
    # ------------------------------------------------------------------

    def total_students(self) -> int:
        return int(self.df["StudentID"].nunique())

    def total_records(self) -> int:
        return int(len(self.df))

    def average_mark(self) -> float:
        return float(self.df["Mark"].mean()) if not self.df.empty else 0.0

    def median_mark(self) -> float:
        return float(self.df["Mark"].median()) if not self.df.empty else 0.0

    def highest_mark(self) -> float:
        return float(self.df["Mark"].max()) if not self.df.empty else 0.0

    def lowest_mark(self) -> float:
        return float(self.df["Mark"].min()) if not self.df.empty else 0.0

    def pass_rate(self) -> float:
        if self.df.empty:
            return 0.0
        return float((self.df["Mark"] >= self.PASS_MARK).mean() * 100)

    def distinction_rate(self) -> float:
        if self.df.empty:
            return 0.0
        return float((self.df["Mark"] >= self.DISTINCTION_MARK).mean() * 100)

    def failing_count(self) -> int:
        return int((self.df["Mark"] < self.PASS_MARK).sum())

    def at_risk_students(self) -> int:
        """Students considered 'at risk': low marks AND poor attendance."""
        if self.df.empty:
            return 0
        mask = (self.df["Mark"] < self.AT_RISK_MARK) | \
               (self.df["Attendance"] < self.AT_RISK_ATTENDANCE)
        return int(self.df.loc[mask, "StudentID"].nunique())

    def average_attendance(self) -> float:
        return float(self.df["Attendance"].mean()) if not self.df.empty else 0.0

    def at_risk_dataframe(self) -> pd.DataFrame:
        """
        Per-student drill-down for the 'At Risk Students' KPI.

        A student is flagged if ANY of their subject records shows a mark
        below AT_RISK_MARK or attendance below AT_RISK_ATTENDANCE. Returns
        one row per flagged student with an aggregated summary and a
        human-readable reason, sorted worst-first.
        """
        columns = ["StudentID", "FirstName", "LastName", "Grade", "Class",
                   "AverageMark", "AverageAttendance", "FailingSubjects", "RiskReason"]
        if self.df.empty:
            return pd.DataFrame(columns=columns)

        low_mark = self.df["Mark"] < self.AT_RISK_MARK
        low_att = self.df["Attendance"] < self.AT_RISK_ATTENDANCE
        at_risk_ids = self.df.loc[low_mark | low_att, "StudentID"].unique()
        if len(at_risk_ids) == 0:
            return pd.DataFrame(columns=columns)

        subset = self.df[self.df["StudentID"].isin(at_risk_ids)]

        # Named aggregation (version-agnostic, no groupby.apply pitfalls)
        agg = subset.groupby("StudentID", as_index=False).agg(
            FirstName=("FirstName", "first"),
            LastName=("LastName", "first"),
            Grade=("Grade", "first"),
            Class=("Class", "first"),
            AverageMark=("Mark", "mean"),
            AverageAttendance=("Attendance", "mean"),
            MinMark=("Mark", "min"),
            MinAttendance=("Attendance", "min"),
            FailingSubjects=("Mark", lambda s: int((s < self.PASS_MARK).sum())),
        )

        # Identify each student's weakest subject (lowest mark record)
        worst_idx = subset.groupby("StudentID")["Mark"].idxmin()
        worst = subset.loc[worst_idx, ["StudentID", "Subject"]].rename(
            columns={"Subject": "WorstSubject"})
        agg = agg.merge(worst, on="StudentID", how="left")

        def build_reason(row):
            reasons = []
            if row["MinMark"] < self.AT_RISK_MARK:
                reasons.append(f"Low mark in {row['WorstSubject']}")
            if row["MinAttendance"] < self.AT_RISK_ATTENDANCE:
                reasons.append("Poor attendance")
            return "; ".join(reasons) if reasons else "Multiple subjects failing"

        agg["RiskReason"] = agg.apply(build_reason, axis=1)

        return agg.sort_values("AverageMark")[columns].reset_index(drop=True)

    # ------------------------------------------------------------------
    # Subject / class level analytics
    # ------------------------------------------------------------------

    def subject_averages(self) -> pd.Series:
        if self.df.empty:
            return pd.Series(dtype=float)
        return self.df.groupby("Subject")["Mark"].mean().sort_values(ascending=False)

    def top_subject(self):
        avg = self.subject_averages()
        return (avg.index[0], avg.iloc[0]) if not avg.empty else ("N/A", 0.0)

    def weakest_subject(self):
        avg = self.subject_averages()
        return (avg.index[-1], avg.iloc[-1]) if not avg.empty else ("N/A", 0.0)

    def class_averages(self) -> pd.Series:
        if self.df.empty:
            return pd.Series(dtype=float)
        return self.df.groupby("Class")["Mark"].mean().sort_values(ascending=False)

    def best_class(self):
        avg = self.class_averages()
        return (avg.index[0], avg.iloc[0]) if not avg.empty else ("N/A", 0.0)

    def worst_class(self):
        avg = self.class_averages()
        return (avg.index[-1], avg.iloc[-1]) if not avg.empty else ("N/A", 0.0)

    def grade_performance(self) -> pd.Series:
        if self.df.empty:
            return pd.Series(dtype=float)
        return self.df.groupby("Grade")["Mark"].mean().sort_index()

    # ------------------------------------------------------------------
    # Student level analytics
    # ------------------------------------------------------------------

    def student_summary(self) -> pd.DataFrame:
        """Per-student aggregate: average mark & attendance across subjects."""
        if self.df.empty:
            return pd.DataFrame()
        agg = self.df.groupby("StudentID").agg(
            FirstName=("FirstName", "first"),
            LastName=("LastName", "first"),
            Grade=("Grade", "first"),
            Class=("Class", "first"),
            AverageMark=("Mark", "mean"),
            AverageAttendance=("Attendance", "mean"),
        ).reset_index()
        return agg.sort_values("AverageMark", ascending=False)

    def top_students(self, n: int = 10) -> pd.DataFrame:
        summary = self.student_summary()
        return summary.head(n)

    def ranking(self) -> pd.DataFrame:
        summary = self.student_summary().reset_index(drop=True)
        summary.insert(0, "Rank", summary.index + 1)
        return summary

    # ------------------------------------------------------------------
    # Distribution / trend helpers
    # ------------------------------------------------------------------

    def pass_fail_counts(self) -> pd.Series:
        if self.df.empty:
            return pd.Series(dtype=int)
        return self.df["Status"].value_counts()

    def marks_distribution(self, bins: int = 10):
        if self.df.empty:
            return np.array([]), np.array([])
        counts, edges = np.histogram(self.df["Mark"], bins=bins, range=(0, 100))
        return counts, edges

    def attendance_trend(self) -> pd.Series:
        """Average attendance grouped by Term (chronological-ish order)."""
        if self.df.empty:
            return pd.Series(dtype=float)
        term_order = ["Term 1", "Term 2", "Term 3", "Term 4"]
        series = self.df.groupby("Term")["Attendance"].mean()
        ordered = [t for t in term_order if t in series.index]
        remaining = [t for t in series.index if t not in term_order]
        return series.reindex(ordered + remaining)

    def attendance_statistics(self) -> dict:
        if self.df.empty:
            return {"mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}
        return {
            "mean": float(self.df["Attendance"].mean()),
            "median": float(self.df["Attendance"].median()),
            "min": float(self.df["Attendance"].min()),
            "max": float(self.df["Attendance"].max()),
        }

    # ------------------------------------------------------------------
    # Full summary dict (used for KPI cards + PDF export)
    # ------------------------------------------------------------------

    def full_summary(self) -> dict:
        top_subj, top_subj_val = self.top_subject()
        weak_subj, weak_subj_val = self.weakest_subject()
        best_cls, best_cls_val = self.best_class()
        worst_cls, worst_cls_val = self.worst_class()

        return {
            "Total Students": self.total_students(),
            "Average Mark": round(self.average_mark(), 1),
            "Median Mark": round(self.median_mark(), 1),
            "Highest Mark": round(self.highest_mark(), 1),
            "Lowest Mark": round(self.lowest_mark(), 1),
            "Pass Rate (%)": round(self.pass_rate(), 1),
            "Distinction Rate (%)": round(self.distinction_rate(), 1),
            "Failing Students": self.failing_count(),
            "At Risk Students": self.at_risk_students(),
            "Average Attendance (%)": round(self.average_attendance(), 1),
            "Top Subject": f"{top_subj} ({top_subj_val:.1f})",
            "Weakest Subject": f"{weak_subj} ({weak_subj_val:.1f})",
            "Best Class": f"{best_cls} ({best_cls_val:.1f})",
            "Weakest Class": f"{worst_cls} ({worst_cls_val:.1f})",
        }
