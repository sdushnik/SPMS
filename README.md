# Smart Student Performance Monitoring System - Sprint 8

Prototype for the PM sprint defense. Sprint 1 (login, dashboard, course performance) and Sprint 2
(attendance, course monitoring) and Sprint 3 (Academic Advisor role, performance trends, Admin role) are kept; Sprint 4 adds
courses requiring attention, cross-course comparison for advisors and the student's academic risk level. Sprint 5 starts the
instructor-side risk tools: at-risk students in a course and students over the attendance threshold. Sprint 6 adds the advisor's
overall risk and risk factors, performance warnings for students and high-risk alerts for advisors. It also corrects the absence rule:
absences are now counted against the 15 classes of the whole semester, not only the classes held so far.
Sprint 7 completes the support cycle: instructors send warning or support messages to students, advisors record
academic support actions and generate a printable student performance report.

## Implemented user stories
| # | Story | Role | Page |
|---|-------|------|------|
| 1 | User Login (now role-based) | All | `/` |
| 2 | View My Dashboard | Student | `/student/dashboard` |
| 3 | View My Course Performance | Student | `/student/courses` |
| 4 | **View My Attendance** | Student | `/student/attendance`, `/student/attendance/<course>` |
| 5 | **Monitor Students in My Course** | Instructor | `/instructor/courses/<course>` |
| 6 | **View Student Attendance in My Course** | Instructor | `/instructor/courses/<course>/attendance` |
| 7 | **Monitor Student Overall Performance** | Academic Advisor | `/advisor/students`, `/advisor/students/<student>` |
| 8 | **View Course Performance Trends** | Student | `/student/trends` |
| 9 | **View Student Performance Trend** | Instructor | `/instructor/courses/<course>/students/<student>` (plus Trend column and *Declining* filter on the course page) |
| 10 | **Identify Courses Requiring Attention** | Student | `/student/focus` (*Study focus*) |
| 11 | **View Performance Across Courses** | Academic Advisor | `/advisor/students/<student>/compare` (*Compare courses* button on the student page) |
| 12 | **View My Academic Risk** | Student | `/student/risk` (*My risk*) |
| 13 | **View At-Risk Students in My Course** | Instructor | `/instructor/courses/<course>/at-risk` (*At-risk students* tab, plus an *at risk* badge on *My courses*) |
| 14 | **View Students Exceeding Attendance Threshold** | Instructor | `/instructor/courses/<course>/attendance-threshold` (*Over absence limit* tab) |
| 15 | **View Student Overall Risk** | Academic Advisor | `/advisor/students` (*Risk* column) and a risk banner on `/advisor/students/<student>` |
| 16 | **View Risk Factors** | Academic Advisor | `/advisor/students/<student>/risk` (*Risk factors* button) |
| 17 | **Receive Performance Warning** | Student | `/student/warnings` (*Warnings* in the menu with an unread badge, banner on the dashboard) |
| 18 | **Receive High-Risk Student Alert** | Academic Advisor | `/advisor/alerts` (*Alerts* in the menu with an unread badge, banner on *My students*) |
| 19 | **Send Warning or Support Message** | Instructor / Student | `/instructor/courses/<course>/messages` (*Messages* tab; *Message* / *Send warning* links on the at-risk, over-limit and student pages). Students read them at `/student/messages` (*Messages* in the menu with an unread badge, banner on the dashboard) |
| 20 | **Record Academic Support Action** | Academic Advisor | `/advisor/students/<student>/support` (*Support history* button, *Support* link in *My students*) |
| 21 | **Generate Student Performance Report** | Academic Advisor | `/advisor/students/<student>/report` (*Performance report* button, *Report* link in *My students*; *Print / save as PDF* button) |

### Sprint 8 additions: weekly topics and missed-class notifications
| # | Feature | Role | Page |
|---|---------|------|------|
| 26 | **Plan the 15-week course topics** and attach materials (links or uploaded files) | Instructor | `/instructor/courses/<course>/topics` (*Topics* tab), `/topics/<week>` |
| 27 | **Missed-class notification**: a student marked absent gets a message with the topic they missed and its materials | Student | `/student/messages` |
| 28 | **Weekly topics and materials** of a course, missed weeks marked | Student | `/student/courses/<course>/topics` |

How it works: in the instructor's *Attendance* tab each class is tied to a week (suggested from the date, changeable).
Saving attendance sends one message per absent student; saving again does not duplicate it, and correcting a student
to *present* removes the unread notice. The message shows the topic and materials as they are *now*, so a topic added
after the class still reaches the student. Uploaded files are kept in `uploads/` (not public: downloads check enrolment).
Settings (`config.py`): `SEMESTER_WEEKS`, `SEMESTER_START`, `NOTIFY_ABSENCE`, `ALLOWED_UPLOAD_EXTENSIONS`, `MAX_CONTENT_LENGTH`.
Rule: every week must have a topic with at least one material. Nobody can be marked absent for a week without one (the
save is refused with a message), and once a class is recorded for a week its topic and last material cannot be removed. Every
demo course has all 15 weeks with materials, and the app fills in any missing demo week or material on start.
The database upgrades itself to schema version 11 on start; existing classes get their week from their date and the demo
courses get a sample 15-week plan.

### Sprint 8b: clearer layout and profiles
- **Instructor course page is split in two sections**: *Students* (performance, at-risk, over absence limit, marks, attendance, messages)
  and *Course content* (weekly topics and materials). The course cards on *My courses* link to both.
- **My profile** (`/profile`, every role): change the display name and upload or remove a profile photo (PNG, JPG, GIF, WebP, up to 2 MB;
  the file type is checked from the file itself). Open it from the menu at the top right or by clicking your name in the sidebar. The photo
  replaces the initial letter in the top bar and sidebar. Photos are stored in `uploads/avatars/` and only the owner can load their own.
- **Readability**: larger text, darker secondary text, no decorative background shapes, roomier tables and forms, clearer tabs, green/red/yellow
  notices only where they mean something, and a working phone layout. All of it is the last block of `static/style.css`.
- The database upgrades itself to schema version 12 (adds `users.photo`).

### Admin role (extra stories 22-25; see the backlog sheet, stories 22-28)
| # | Story | Page |
|---|-------|------|
| 22 | **Manage Users** (add, edit, password reset, delete) | `/admin/users` |
| 23 | **Manage Courses and Instructors** (create, edit, delete, assign instructor) | `/admin/courses` |
| 24 | **Manage Enrollments** (enroll, unenroll with warning) | `/admin/enrollments` |
| 25 | **Assign Advisors to Students** | `/admin/advisors` |

## Run (macOS)
```bash
brew services list
# Start the PostgreSQL formula shown by the previous command, if it is stopped.
createdb spms_db
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```
The app uses your operating-system username as the default PostgreSQL role. If your PostgreSQL
role differs, set `SPMS_DB_USER` and, if needed, `SPMS_DB_PASSWORD`, `SPMS_DB_HOST`,
`SPMS_DB_PORT`, or `SPMS_DB_NAME` before starting the app. The schema and demo data are created
on first run. Open http://127.0.0.1:5001.

To reset the demo data, drop and recreate `spms_db` with `dropdb spms_db` and `createdb spms_db`,
then restart the app. This deletes all data in that database.

Demo data note: Nursultan's Database Systems now has 5 absences (it was 4 of 12 before the 15-class rule), so he is still over the
limit in three courses. To get the updated demo data, drop and recreate `spms_db` (see above); the rule itself needs no reset.
An existing Sprint 6 database is upgraded in place to version 10 (the new tables start empty); a fresh one also gets demo messages and support actions.

The login page has **Student / Instructor / Advisor / Admin** demo buttons that fill the email and password
fields; click **Log In** to submit. They are controlled by `DEMO_LOGINS` in `config.py` (set it to `[]` to hide them).

Instructors can open a course's **Marks** tab to enter a named assessment, date and marks for enrolled students.
Each assessment belongs to the **Prefinal (60%)** or the **Final (40%)** part of the grade and has a maximum score and a weight
(its percentage of the whole course grade). The weights inside a part can never add up to more than that part's share, so a course
can never pass 100%. Inside a part the instructor is free to choose any number and mix of assessments: for example 2 quizzes and
2 assignments, or 2 midterms, 2 quizzes and 2 assignments. The **Grading plan** box on the Marks tab shows how much of each part is
planned and how much is still free. A mark on the same date for the same assessment updates that entry.
In the **Attendance** tab, select a class date, mark every enrolled student present or absent, then save. Saving
again for that date updates the existing attendance records.

## Demo accounts (password for all: `123456`)
| Role | Email | Notes |
|------|-------|-------|
| Student | `student@sdu.edu.kz` | Aruzhan, 5 courses, one "close to limit" (Computer Networks), Computer Networks declining |
| Instructor | `instructor@sdu.edu.kz` | Dr. Madina Serikova: Project Management, Database Systems, Cloud Computing |
| Instructor | `instructor2@sdu.edu.kz` | Prof. Daniyar Omarov: NLP, Computer Networks |
| Admin | `admin@sdu.edu.kz` | The one fixed admin account (cannot be deleted, no second admin can be created) |
| Advisor | `advisor@sdu.edu.kz` | Dr. Aigul Nurgaliyeva: Aruzhan, Nursultan, Dana, Timur, Dias |
| Advisor | `advisor2@sdu.edu.kz` | Dr. Bakhyt Sarsenov: Alikhan, Madina, Yerlan, Aigerim, Saltanat |
| Student | `nursultan.bekov@sdu.edu.kz` | Over the absence limit in 3 courses (at-risk demo) |
| Student | `dias.kenzhebayev@sdu.edu.kz` | Cloud Computing grade not posted yet (N/A demo) |

Other students: alikhan.sadykov, dana.kassymova, madina.omarova, yerlan.tulegenov,
aigerim.zhunusova, timur.abdrakhmanov, saltanat.nurpeisova (all `@sdu.edu.kz`).

## Business rules (change in `config.py`)
- **Absence limit: 30% of the whole semester.** SDU policy: one semester has **15 classes per course = 100%**
  (`SEMESTER_CLASSES`), whether or not they have all been held yet. A student must **retake** the course when
  absences are *more than* 30% of those 15 classes. Exactly 30% is still allowed, so 4 absences (26.7%) is fine and the
  5th (33.3%) means a retake. Instructors cannot record more than 15 classes per course.
- **Close to limit:** 20% up to 30% absent (warning colour).
- Absence % = absences / 15 semester classes, calculated from per-class records (not a stored number).
  Attendance % = 100 - absence %. The pages also show how many classes have been held so far and how many
  more absences the student can afford.
- Performance bands (instructor view): 85+ Excellent, 70-84 On track, 60-69 Needs support, 40-59 Medium, below 40 Critical.
  "Need support" = Needs support + Critical + Retake (grades below 70%; Medium is 40-59%, Critical is below `GRADE_CRITICAL`, 40%).
- **Performance trend:** each course has 5 graded assessments. Trend = average of the latest 2 results minus
  average of the earliest 2. A change of +3 points or more is *Improving*, -3 or less is *Declining*,
  otherwise *Stable*. Fewer than 3 results (e.g. no grade posted yet) shows *Not enough data*.
  Thresholds: `TREND_THRESHOLD`, `TREND_MIN_RESULTS` in `config.py`.
- **Grading periods (`GRADING_PERIODS` in `config.py`):** Prefinal 60% + Final 40% = 100%. Saving an assessment is refused when its weight does not
  fit in the free part of its period (the assessment being edited does not count against itself). `ASSESSMENT_TYPES` only fills the name suggestions.
- **Assessment marks:** instructors enter a named assessment, date and maximum score, then record each student's mark.
  Marks are stored in `grade_history` and can be edited. Each result is normalized to a percentage and multiplied
  by its course weight; the course grade is the weighted sum divided by the sum of recorded weights.
- **Retake only by attendance:** a retake is decided only by absences above 30% of the semester. No grade, prefinal result or forecast ever says "retake";
  a low grade gives the *Critical grade* warning (below 40%) at most. A grade of 40-59% is shown as *Medium*, below 40% as *Critical*, and the forecast target for it is called "Reach the minimum".
- **Course risk (stories 10, 11, 12):** each warning sign adds points to a course: grade below 40 = 3, grade 40-59 = 2, grade 60-69 = 2,
  absences over the limit = 3, absences from 20% up to the limit = 2, absences below 20% = 0, declining trend = 1, only when results fall by 5 points or more (`RISK_POINTS`, `TREND_RISK_DROP` in `config.py`).
  A few absences below 20% add **0** points (`absence_some`): missing one or two of 15 classes is normal and must not flag a student.
  0 points = **Low**, 1-3 = **Medium** (`RISK_MEDIUM_AT`), 4 or more = **High** (`RISK_HIGH_AT`). A course with no posted grade
  and no warning sign is **Cannot be calculated** rather than Low.
- **Courses requiring attention (story 10):** a course needs attention when its risk is Medium or High, and is listed with the
  reasons, highest points first. Low-risk courses are listed as *Going well*. If no course needs attention the page says so.
- **Overall academic risk (story 12):** the highest course risk. With no rateable course it shows *Cannot currently be calculated*.
- **Cross-course comparison (story 11):** needs grades in at least two courses. Shows the strongest and weakest course, the gap,
  each course against its class average, and which areas are stronger or need attention (same rules as story 10).
- **At-risk students in a course (story 13):** the same course-risk rules as stories 10 and 12, applied to every student of the
  instructor's course. A student is *at risk* when their risk in that course is Medium or High. The list shows highest risk first,
  with the reasons (grade, attendance, trend), and can be limited to *High risk*. Students with no grade and no warning sign are
  not listed; the page tells the instructor how many cannot be rated yet. If nobody qualifies the page says so.
- **Attendance threshold (story 14):** the configured threshold is the absence limit (`ABSENCE_LIMIT_PCT`, 30% of the
  15 semester classes). A student is listed only when absences are *more than* the threshold, so exactly 30% is not listed and one
  more absence is (4 of 15 is not listed, 5 of 15 is). The list shows absences out of the semester classes, the absence rate and
  how many absences over the allowed number (4), most absent first. Students with no attendance
  records are not listed. If nobody exceeds the threshold the page says so.
- **Overall risk for the advisor (story 15):** the same rule as story 12 (highest course risk), shown as a *Risk* column in
  *My students* and as a banner on the student's page. With no rateable course it says *Cannot currently be calculated*.
- **Risk factors (story 16):** for every course the three indicators behind the level are shown with the measured data, the rule
  that applies and the points earned out of the maximum: *Grade* (3 / 3), *Attendance* (absences out of the 15 semester classes,
  3 / 3) and *Performance trend* (1 / 1). *Key contributing factors* ranks every factor that adds points, biggest first. An
  indicator without data (no grade, no attendance, fewer than 3 results) is shown as unavailable and listed in a notice instead
  of being counted as zero risk. The factors use the same code (`services.risk_factors`) as the risk level, so they always add up.
- **Performance warnings (story 17):** a student gets a warning per course when the grade is below 40% (*critical*), when
  absences are over 30% of the semester (*critical*, retake) or when absences are at 20% up to the limit (*early warning*).
  Rules: `STUDENT_WARNINGS` in `config.py`. No grade and no attendance records means no warning. Critical warnings are listed first.
- **High-risk alerts (story 18):** an advisor gets one alert per assigned student whose overall risk is **High**
  (`ADVISOR_ALERT_LEVELS`), listing the high-risk courses and reasons. Medium and Low risk create no alert.
- **How alerts work (stories 17, 18):** alerts are stored in the `alerts` table and re-checked whenever the student or advisor opens a
  page. A new condition creates an *unread* alert (menu badge); a condition that still holds keeps its read state and refreshed text;
  a condition that no longer holds is closed and moved to *Earlier warnings / Earlier alerts*. If it comes back, a new alert is created.
  A worsening (early warning to *limit exceeded*) is a new critical alert. Only one active alert exists per condition.
- **Messages (story 19):** an instructor picks a student **enrolled in their own course**, a type (*Warning* or *Support message*), a
  subject and a message (at least 10 characters). The *Message* links in the other tabs fill in a suggested text from the student's
  data, which the instructor can edit. Every send attempt is stored in `messages`. It is **Delivered** only when it really reached the
  student's inbox; the student then sees it under *Messages* (unread badge, *Mark as read*). If the messaging service is off
  (`MESSAGING_ENABLED = False`) or the save fails, the page says the message was **not delivered**, keeps the typed text, lists the
  attempt as *Not delivered* with the reason and the student never sees it.
- **Support actions (story 20):** an advisor records a type of support (`SUPPORT_ACTION_TYPES`), the date (not in the future), what was
  done (at least 10 characters) and an optional follow-up. Missing or invalid details are refused and nothing is saved. Actions cannot be
  edited or deleted, so the history stays reliable; they are shown newest first with the advisor's name. Only the student's own advisor can
  open or add to the history.
- **Performance report (story 21):** one printable page for an assigned student: summary, grades and attendance by course, trends, risk with reasons,
  support history and the messages sent by instructors. Nothing is guessed: a missing grade, attendance or trend shows *Not available*, the
  average grade says how many courses it is based on, and a **Some data is missing** box lists every gap. A student with no enrolled course gets
  no report, only an explanation.
- **Advisors:** every student has exactly one advisor (`users.advisor_id`). An advisor sees only assigned students.
- **Admin rules:** deletes are **permanent**. Deleting a student removes their enrollments, attendance and results;
  deleting a course removes its sessions, attendance, enrollments and results; unenrolling a student removes their
  grade, attendance and results for that course. Each of these first shows a confirmation page that lists exactly
  what will be lost. An **instructor who still teaches courses cannot be deleted** (reassign the courses first).
  Deleting an advisor leaves their students without an advisor. The admin sets the first password (minimum 6
  characters) and can reset it later. Course codes and e-mails must be unique. All admin forms carry an
  anti-forgery token.
- Access control: students see only their own data; an instructor sees only courses assigned to them
  (another instructor's course returns 404); an advisor sees only assigned students (others return 404);
  the wrong role gets 403.

## Defense demo script
1. **Story 1** - wrong password shows the error; log in as `student@sdu.edu.kz`.
2. **Stories 2-3** - dashboard shows the attendance warning banner; open *My courses*.
3. **Story 4** - *My attendance*: Computer Networks is "Close to limit"; open it to see class-by-class records.
4. Log out and log in as `instructor@sdu.edu.kz` - lands on *My courses* (role-based login).
5. **Story 5** - open Project Management; filter *Need support*; sort by grade (Nursultan is Critical).
6. **Story 6** - *Attendance* tab: matrix of P/A per class, most absences first; Nursultan is over the limit.
7. **Story 9** - on *Project Management* click the *Declining* filter (Nursultan, Dana), open Nursultan: chart
   of his results against the class average.
8. Log in as `student@sdu.edu.kz` -> **Story 8** *My trends*: Computer Networks (declining) is listed first.
8b. Still as the student -> **Story 10** *Study focus*: Computer Networks is priority 1 with its two reasons, the other four
   courses are *Going well*. **Story 12** *My risk*: overall **Medium risk**, with Computer Networks the only medium course.
   Log in as `nursultan.bekov@sdu.edu.kz` to show **High risk** and all three courses needing attention.
8c. Log in as `instructor@sdu.edu.kz`, open Project Management -> **Story 13** *At-risk students* tab: Nursultan (**High**) and
   Dana (**Medium**) with their reasons; the *High risk* filter leaves only Nursultan. **Story 14** *Over absence limit* tab: only
   Nursultan (5 of 15 absent, 1 over the allowed 4). Dana (3 of 15, 20%) is *close* to the limit but not listed.
8d. Log in as `student@sdu.edu.kz` -> **Story 17** *Warnings* (red badge in the menu, banner on the dashboard): one early warning,
   *Close to the absence limit in Computer Networks* (3 of 15 classes, can miss 1 more). *Mark all as read* removes the badge.
   Log in as `nursultan.bekov@sdu.edu.kz`: 5 warnings, critical first (grades in Project Management and Cloud Computing, absence
   limit exceeded in all three courses). `alikhan.sadykov@sdu.edu.kz` has none: *No warnings right now*.
8e. Live demo of the corrected absence rule: as `instructor@sdu.edu.kz` open Project Management > *Attendance*, record three new classes
   with everybody *Absent*; Aruzhan's page shows 4 of 15 absent (26.7%) and a new early warning; a fifth absence turns it into
   *Absence limit exceeded* (33.3%). A 16th class date is refused.
9. Log in as `advisor@sdu.edu.kz` -> **Story 7** *My students*: open Nursultan for the cross-course overview.
9a. **Story 15** - *My students* now has a *Risk* column (Nursultan, Timur and Dias High; Aruzhan and Dana Medium) and every
    student page opens with the overall risk banner.
9c. **Story 16** - on Nursultan's page click **Risk factors**: key contributing factors ranked by points, then a card per course
    with Grade / Attendance / Trend, the data (e.g. *5 of 15 classes absent (33%)*) and the points (3 / 3). Open Dias: Cloud
    Computing shows *Not posted* and a notice that some risk factors are unavailable.
9d. **Story 18** - *Alerts* (badge 3): Nursultan, Timur and Dias *at high risk*, with the courses and reasons. *Mark all as read*
    clears the badge. As `advisor2@sdu.edu.kz` only Yerlan is alerted (Computer Networks).
9b. On Nursultan's (or Aruzhan's) page click **Compare courses** -> **Story 11**: bars per course with class-average ticks,
    strongest/weakest course, and the *Areas requiring attention* list.
9e. **Story 19** - log in as `instructor@sdu.edu.kz`, open Project Management > *Over absence limit* and click *Send warning* next to Nursultan: the form is
    filled in; send it. The *Messages* tab lists it as *Delivered*. Log in as `nursultan.bekov@sdu.edu.kz`: *Messages* has a red badge and the
    text. To show the failure scenario set `MESSAGING_ENABLED = False` in `config.py`, restart and send again: the page says *NOT delivered*,
    keeps the text and the student's inbox stays unchanged.
9f. **Story 20** - as `advisor@sdu.edu.kz` open Nursultan > *Support history*: two earlier interventions are listed. Save a new one, then try to save
    with an empty *What was done*: it is refused and nothing is saved.
9g. **Story 21** - on Nursultan's page click *Performance report*: all five sections and the support history. Open Dias's report: a *Some data
    is missing* box shows the unposted Cloud Computing grade and the empty support history, and the figures say *Not available*. *Print / save as PDF* gives a clean page.
9h. **Sprint 8** - as `instructor@sdu.edu.kz` open Project Management > *Topics* (15 planned weeks), edit a week and add a link or a PDF. In *Attendance*
    pick a new date (e.g. 2026-10-05), mark `student@sdu.edu.kz` absent and save. Log in as that student: *Messages* shows "Missed class" with the topic and materials.
10. Log in as `admin@sdu.edu.kz` -> **Stories 22-25**: add a student with a password, create a course, assign an
    instructor, enroll the student, assign an advisor; log in as the new student to show it works.
11. Try to delete `instructor@sdu.edu.kz` (blocked, courses listed); unenroll Aruzhan from a course to show the
    data-loss warning (cancel it).
12. **Access control** - while logged in as the instructor, open `/student/dashboard` (403) and
   `/instructor/courses/4` (404, course belongs to the other instructor). As the advisor, Madina's page
   (`/advisor/students/<her id>`) is 404 because she belongs to the other advisor.

## Project structure
```
app.py            app factory, error pages, starts the server
config.py         thresholds and settings
db.py             schema + automatic database setup
seed.py           demo data
auth.py           login/logout, role_required decorator
student.py        student routes (stories 2, 3, 4, 8, 10, 12, 17, 19, 27, 28)
instructor.py     instructor routes (stories 5, 6, 9, 13, 14, 19, 26, 27)
admin.py          admin routes (stories 22-25)
advisor.py        advisor routes (stories 7, 11, 15, 16, 18, 20, 21)
services.py       attendance/grade/trend/risk rules and SQL queries
charts.py         small SVG line chart used by the trend pages
templates/        base layout, _macros.html, student/, instructor/, advisor/, admin/, errors/
static/           style.css, images/sdu-campus.jpg
docs/QA_TEST_CASES.md
```
Database: PostgreSQL (current schema version 13). Schema version 10 added the `messages` and `support_actions` tables (stories 19 and 20; version 7-9 changed `grade_history`). Schema version 6 adds the `alerts` table (stories 17 and 18); version 5 added the `Admin` role and
`ON DELETE CASCADE` rules. Databases at version 4 or 5 are **upgraded in place** (`MIGRATIONS` in `db.py`), so data entered by the admin is kept; only a database
older than version 4 is dropped and rebuilt with demo data. To add a later schema change, bump `SCHEMA_VERSION` and
add a step to `MIGRATIONS`.

Old Sprint 1 URLs `/dashboard` and `/courses` moved to `/student/dashboard` and `/student/courses`.

## Production notes
Set `SPMS_SECRET_KEY` (session signing) before any real deployment and set `DEMO_LOGINS = []` in `config.py`. Debug mode is **off by default**; start with `SPMS_DEBUG=1 python app.py` only on your own machine (the debugger must never be reachable from a network). The app prints a warning at start-up while the demo secret key is in use.

Profile rule: only the administrator can change a name (My profile for the admin, or Users > Edit). Students, instructors and advisors can only change their photo; a name change from them is refused (403).

### Final-grade forecast and what-if (`forecast/` package)
Students see the final grade they can expect in each course, the score they need on the remaining work, and a what-if.
Nothing here changes a grade; it is an estimate for planning.

| Page | What it shows |
|------|---------------|
| `/student/forecast` (*Grade forecast* in the menu) | Every course: grade so far, share graded / still to come, the **prefinal** and the **final** each with its expected result, **expected course grade with a likely range**, chance to reach the minimum grade and to be on track |
| `/student/forecast/<course>` | **Prefinal and final cards** (points earned, expected result, score needed on the rest of that part and the chance of every target); chart of the results; **what you need** for the course targets; the **what-if** (one slider per part) and why the model expects what it does |

- **How the number is made:** the final grade is the posted part (known exactly) plus the part still to come. A ridge-regression model estimates the average score on the part
  still to come from six inputs: grade so far, latest 2 results, direction and spread of the results, absences and the class average (`forecast/features.py`).
  The likely range (80%) comes from a second small model of the error size. The estimate is combined with the posted grade using the app's own rule:
  `final = (grade so far x graded weight + remaining score x remaining weight) / 100`.
- **Per period:** every part is forecast on its own as a percentage of itself (for example 44 of 60 points = 73%). The period points always add up to the course grade.
  Targets for a period use the same thresholds (50 / 60 / 70 / 85) on that percentage; the model's estimate for the work still to come is used for both parts.
- **What you need** is exact arithmetic: `needed = (target x 100 - grade so far x graded weight) / remaining weight`. It does not use the model.
- **What-if:** choose an average score for the remaining work of the prefinal and of the final (0-100 each) and a number of classes you might miss. You get the final grade, which targets it reaches, a table of
  outcomes for 40-100%, and a warning when the extra absences go over the 30% limit (retake whatever the grade). If you do not choose a score, the model's estimate
  (adjusted for the extra absences) is used.
- **Remaining work:** `100 - sum of weight_pct of the posted assessments`, counted per period (`cap - posted weight`). Old data above a period's cap is scaled down so a period never counts for more than its share. When all 100% is posted the page shows the final grade and nothing to forecast.
  **Demo data:** the five demo assessments are now worth 10% each, all in the prefinal (50 of its 60%), so 10% of the prefinal and the whole 40% final are still to come.
  To get this demo data, drop and recreate `spms_db` (see above). An existing database is upgraded in place (schema version 13: new `grade_history.period` column, old rows become
  *prefinal*); a course whose assessments add up to 100% simply shows its final grade.
- **Settings** (`config.py`): `FORECAST_ENABLED`, `GRADING_TOTAL_WEIGHT`, `GRADING_PERIODS`, `FORECAST_TARGETS`.
- **Runtime needs no ML library:** `forecast/predict.py` reads `forecast/model.json`. Retrain with `pip install -r requirements-ml.txt` and `python forecast/train.py`.
- **Data:** the prototype has ~10 students, too few to learn from, so the default training data is **simulated**. On held-out simulated data the average error is 7.7 points
  (guessing "same as the grade so far" gives 8.6) and the 80% range contains the real score 80% of the time. These numbers describe the simulator, not real students.
  With real history export `grade, recent_avg, slope, spread, absence_pct, class_avg, target` to a CSV and run `python forecast/train.py --csv data.csv`.
