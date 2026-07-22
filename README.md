# 🎓 Student Performance Dashboard

A modern, Power BI-inspired **Business Intelligence desktop application** for analyzing student
academic performance — built entirely in Python with Tkinter, Pandas, NumPy, and Matplotlib.

Designed for schools, colleges, and universities that need a fast, offline, no-cloud-dependency
way to turn raw student CSV data into KPIs, charts, and exportable reports.

---

## 📋 Project Overview

Student Performance Dashboard loads a CSV of student records (marks, attendance, subjects,
classes, grades) and instantly surfaces:

- Key performance indicators (pass rate, distinction rate, at-risk students, etc.)
- Eight interactive chart types
- A searchable, sortable, paginated student table
- Multi-dimensional filtering (grade, class, subject, gender, attendance, term)
- One-click export to CSV, Excel, PNG, and PDF

The app ships with a realistic ~1000-student sample dataset generator, so it works out of the
box with zero configuration.

---

## ✨ Features

### Dashboard KPIs
- Total Students · Average Mark · Highest Mark · Lowest Mark
- Pass Rate · Distinction Rate · At-Risk Students · Average Attendance

### Charts
- Average Marks per Subject
- Pass vs Fail (pie)
- Attendance Trend (by term)
- Top 10 Students
- Performance by Grade
- Marks Distribution (histogram)
- Subject Comparison
- Student Ranking

### Filtering
Filter live by Grade, Class, Subject, Gender, minimum Attendance %, and Term/Date — the entire
dashboard (KPIs, charts, table) updates automatically.

### Student Table
Search by name/ID, click column headers to sort, and page through results — displaying Student
ID, Name, Surname, Gender, Grade, Subject, Mark, Attendance, and Status.

### Analytics Engine (`analytics.py`)
Average, median, highest/lowest mark, pass rate, distinction rate, failing-student count, top &
weakest subject, best & worst class, and full attendance statistics — all decoupled from the GUI.

### Export
- Filtered data → **CSV**
- Full report → **Excel** (`openpyxl`)
- Any chart → **PNG**
- Full KPI + chart summary → **PDF report**

### Polish
- Animated fade-in on launch
- Splash/loading screen with progress animation
- Smooth KPI count-up animation
- Hover effects on all buttons and nav items
- Progress bar during export operations
- Robust error handling for missing/invalid/duplicate data

---

## 🖼️ Screenshots

> Screenshots are generated at runtime — launch the app to see the live dashboard, charts,
> student table, and report pages in action.

---

## ⚙️ Installation

**Requirements:** Python 3.9+ (Tkinter ships with most standard Python installers)

```bash
# 1. Clone or download this project
cd Student-Performance-Dashboard

# 2. (Recommended) create a virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

> **Note (Linux):** if Tkinter is not already installed, run:
> `sudo apt-get install python3-tk`

---

## ▶️ Usage

```bash
python app.py
```

On first run, the app automatically generates a realistic `data/students.csv` (~1000 students)
if one does not already exist. From there:

1. Use the **sidebar** to navigate between Dashboard, Students, Performance, Attendance, Charts,
   Reports, Settings, and About.
2. Use the **top filter bar** to narrow the dataset by grade, class, subject, gender, attendance,
   or term.
3. Visit **Students** to search, sort, and page through individual records.
4. Visit **Reports** to export the current (filtered) view to CSV, Excel, PNG, or PDF.
5. Visit **Settings** to load a different CSV file or change table page size.

### Using your own data
Load any CSV via **Settings → Load Different CSV**, as long as it contains these columns:

```
StudentID, FirstName, LastName, Gender, Grade, Class, Subject, Mark,
Attendance, Teacher, Term, AcademicYear, Status
```

The app validates and auto-cleans the file (duplicate IDs, invalid marks/attendance, missing
values) and reports any issues it fixed.

---

## 🛠️ Technologies

| Purpose            | Library      |
|---------------------|--------------|
| GUI                 | Tkinter / ttk |
| Data processing     | Pandas       |
| Numerical operations| NumPy        |
| Charting            | Matplotlib   |
| Excel export        | openpyxl     |

---

## 📁 Project Structure

```
Student-Performance-Dashboard/
│
├── app.py            # Entry point: splash screen, fade-in, bootstrapping
├── dashboard.py       # Tkinter GUI: sidebar, pages, charts, table, filters
├── analytics.py       # Pure analytics engine (no GUI dependencies)
├── utils.py           # Data generation, validation, and export helpers
├── data/students.csv  # Auto-generated sample dataset (~1000 students)
├── charts/            # Default location for exported chart PNGs
├── exports/           # Default location for exported CSV/Excel/PDF reports
├── assets/            # Reserved for icons / static assets
├── requirements.txt
├── README.md
└── LICENSE
```

---

## 🚀 Future Improvements

- SQLite / database backend for larger datasets
- User authentication & role-based views (teacher / admin)
- Predictive analytics (at-risk student forecasting via simple ML)
- Multi-language support
- Dark mode theme
- Scheduled/automated report emailing

---

## 📄 License

Released under the [MIT License](LICENSE).
