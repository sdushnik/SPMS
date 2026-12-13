# QA Test Cases - Sprint 8

Result scale from the backlog: **Pass** = works and shows the expected result, **Fail** = information or
action missing/incorrect/unavailable, **Deferred** = result returned with unacceptable delay.
Password for all demo accounts: `123456`. Rule under test: a semester has 15 classes (= 100%); absences above 30% of those 15 (5 or more) = limit exceeded, retake.
Risk rule used in the expected values: a few absences below 20% add no risk points; Medium = 1-3 points, High = 4 or more (`RISK_POINTS`, `RISK_MEDIUM_AT`, `RISK_HIGH_AT` in `config.py`).
Fill in the *Result* column during the defense.

## UserStory1QAT - Story 1: User Login (all roles)
Pre-requirement: user accounts exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 1.1 | Scenario 1: log in with each demo account (student, instructor, advisor, admin) | Student opens *Dashboard*, instructor *My courses*, advisor *My students*, admin *Users* (only the functions of that role) | |
| 1.2 | Scenario 2: enter a valid e-mail with a wrong password and submit | Login is rejected, the page stays on the login form and shows "Invalid email or password" | |
| 1.3 | Open `/student/dashboard` while logged out | Redirected to the login page | |
| 1.4 | Log in as an instructor and open `/student/dashboard` | 403 Access denied | |
| 1.5 | Click *Log out*, then press the browser's Back button and reload | Login page is shown; no data of the previous user | |

## UserStory2QAT - Story 2: View My Dashboard (student)
Pre-requirement: student logged in and academic data exists.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 2.1 | Scenario 1: log in as `aruzhan.zhumabayeva@sdu.edu.kz` | 5 courses, average grade **83.8%**, attendance **90.7%** (7 absences of 75), one card per course | |
| 2.2 | Log in as `dias.kenzhebayev@sdu.edu.kz` | Cloud Computing shows **Not posted / N/A**; the average says it is based on 2 of 3 courses | |
| 2.3 | Scenario 2: log in as a student with no enrolments (create one as admin) | "Academic data is currently unavailable"; no numbers, no error | |

## UserStory3QAT - Story 3: View My Course Performance (student)
Pre-requirement: course grades are available.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 3.1 | Scenario 1: log in as `aruzhan.zhumabayeva@sdu.edu.kz`, open *My courses* | Cloud Computing 91%, Database Systems 85%, Project Management 88%, Natural Language Processing 79%, Computer Networks 76%, each with attendance status | |
| 3.2 | Scenario 2: log in as `dias.kenzhebayev@sdu.edu.kz`, open *My courses* | Cloud Computing shows **Not posted / N/A** (performance data unavailable), the other courses are normal | |
| 3.3 | Student with no enrolments | "Course performance data is unavailable" | |

## UserStory6QAT - Story 4: View My Attendance (student)
Pre-requirement: student logged in, attendance records exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 4.1 | Log in as `aruzhan.zhumabayeva@sdu.edu.kz`, click *My attendance* | One card per enrolled course (5) with attendance %, classes attended/missed/held | |
| 4.2 | Check Computer Networks card | 80% attendance, 3 missed of 15 semester classes (12 held so far), status **Close to limit**, amber bar, hint "You can miss 1 more class" | |
| 4.3 | Check Cloud Computing card | 100% attended, 0 missed, **Good standing** | |
| 4.4 | Compare the overall attendance tile with the course cards | 7 absences out of 75 semester classes (5 courses x 15) = **90.7%** attendance | |
| 4.5 | Click *See class-by-class attendance* on any course | 12 rows (classes held so far), newest first, Present/Absent badges; counts match the card; tiles show "12 of 15 classes held" | |
| 4.6 | Log in as `nursultan.bekov@sdu.edu.kz`, open *My attendance* | Project Management 5 of 15 absent (33.3%) shows **Limit exceeded** (red) with the "must retake / talk to your instructor" message | |
| 4.7 | Log in as `alikhan.sadykov@sdu.edu.kz` (not enrolled in NLP) and open `/student/attendance/4`, then `/student/attendance/1` (Project Management, enrolled) | NLP returns 404; Project Management opens | |
| 4.8 | Open `/student/attendance` while logged out | Redirected to login | |
| 4.9 | Log in as `madina.serikova@sdu.edu.kz`, open `/student/attendance` | 403 Access denied | |

## UserStory9QAT - Story 5: Monitor Students in My Course (instructor)
Pre-requirement: instructor is assigned to the course.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 5.1 | Log in as `madina.serikova@sdu.edu.kz` | Lands on *My courses* with 3 courses (PM, DB, CC) | |
| 5.2 | Open Project Management | 7 students listed with grade, performance band, attendance | |
| 5.3 | Check summary tiles | Student count, average grade, highest/lowest, need-support count are consistent with the table | |
| 5.4 | Click filter *Need support* | Only students with grade below 70: just Nursultan (55, Critical). Dana (74) is not listed | |
| 5.5 | Sort by *Grade* | Lowest grade first; "Not posted" grades last | |
| 5.6 | Open Cloud Computing and find Dias Kenzhebayev | Grade shows **N/A**, band "Not posted", page does not crash | |
| 5.7 | Log in as `daniyar.omarov@sdu.edu.kz`, open `/instructor/courses/1` (Project Management) | 404 - instructors only see their own courses | |
| 5.8 | Log in as a student, open `/instructor/courses` | 403 Access denied | |

## UserStory12QAT - Story 6: View Student Attendance in My Course (instructor)
Pre-requirement: course attendance records exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 6.1 | As `madina.serikova@sdu.edu.kz`, open Project Management > *Attendance* tab | Table with one row per student and 12 class columns showing P/A | |
| 6.2 | Check ordering | Students with the most absences first (Nursultan 5/15 at the top) | |
| 6.3 | Check Nursultan's row | 66.7% attendance, 5/15 absent (33%), **Limit exceeded**; the five A cells match the number of absences | |
| 6.4 | Check footer row | "Present in class" per date; present count = 7 enrolled minus that day's absences | |
| 6.5 | Click *Attendance concern* filter | Only students that are Close to limit or Limit exceeded | |
| 6.6 | Boundary test (15-class semester): 2 absences = 13.3% -> Good standing; 3 absences = 20% -> Close to limit; 4 absences = 26.7% -> Close to limit (still allowed); 5 absences = 33.3% -> Limit exceeded. The denominator is always 15, never the classes held so far | Matches rule (`services.attendance_stats`) | |
| 6.7 | Change `ABSENCE_LIMIT_PCT` in `config.py` to 25, restart | Statuses update everywhere without code changes | |
| 6.8 | Open another instructor's course attendance URL | 404 | |
| 6.9 | On a course's *Attendance* tab, select a date, mark each enrolled student present/absent, and save | A success message appears; the selected date appears in the attendance matrix with the updated attendance totals | |
| 6.10 | Reopen the same date, change one student's status, and save | The existing record is updated rather than duplicated; attendance percentages and flags recalculate | |
| 6.11 | Submit attendance without choosing a status for every enrolled student | Validation message appears; no attendance is saved | |
| 6.12 | In a course with 15 recorded classes, try to save attendance for a new 16th date | Error "This course already has all 15 classes of the semester"; nothing saved. Editing an existing date still works | |
| 6.13 | Early-semester check: a student with 1 absence after only 3 classes held | Absence rate is 1/15 = 6.7% (Good standing), not 33% | |

## Instructor marks entry
Pre-requirement: instructor is assigned to a course with enrolled students.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| M.1 | Open a course and click *Marks* | Enrolled students are listed with current course grades and fields for marks | |
| M.2 | Enter an assessment name, date, maximum score, weight and marks for some or all students; save | Marks appear in assessment history and each student's course grade uses the weighted assessment results | |
| M.3 | Enter a mark outside 0-100 or submit without any marks | Validation message appears and no marks are saved | |
| M.4 | Save another mark for the same student on the same date | That student's entry for the date is updated; a duplicate is not created | |
| M.5 | Open another instructor's course marks URL | 404 | |

## UserStory15QAT - Story 7: Monitor Student Overall Performance (advisor)
Pre-requirement: student academic records exist and the student is assigned to the advisor.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 7.1 | On the login page click the **Advisor** button | Lands on *My students* | |
| 7.2 | Check the list | 5 students (Aruzhan, Dana, Dias, Nursultan, Timur) with courses, average grade, attendance, flags | |
| 7.3 | Open Nursultan Bekov | 3 courses; average grade **58.0%**; attendance concern on all 3; Critical / Needs support badges | |
| 7.4 | Compare tiles with the course table | Need-support and attendance-concern counts match the rows | |
| 7.5 | Open Dias Kenzhebayev | Cloud Computing grade shows N/A, page does not crash | |
| 7.6 | Log in as `bakhyt.sarsenov@sdu.edu.kz`, open Nursultan's URL | 404 (not assigned) | |
| 7.7 | Log in as `bakhyt.sarsenov@sdu.edu.kz` | Sees only Alikhan, Madina, Yerlan, Aigerim, Saltanat | |
| 7.8 | Log in as a student or instructor, open `/advisor/students` | 403 Access denied | |
| 7.9 | Open `/advisor/students` while logged out | Redirected to login | |

## UserStory4QAT - Story 8: View Course Performance Trends (student)
Pre-requirement: historical course results exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 8.1 | Log in as `aruzhan.zhumabayeva@sdu.edu.kz`, click *My trends* | One card per course (5) with trend badge, mini chart, 5 results each | |
| 8.2 | Check order | Computer Networks (Declining) first; Natural Language Processing (Improving) last | |
| 8.3 | Check Computer Networks | Declining, **-8 pts** (-8.5: recent average vs early average); banner "1 course declining" | |
| 8.4 | Log in as `dias.kenzhebayev@sdu.edu.kz` | Cloud Computing shows **Not enough data** / no graded results; page does not crash | |
| 8.5 | Log in as `nursultan.bekov@sdu.edu.kz` | All 3 courses Declining, banner lists them | |
| 8.6 | Boundary: results 70,70,73,73 (+3) -> Improving; 70,70,72,73 (+2.5) -> Stable; only 2 results -> Not enough data | Matches rule in `services.trend_stats` | |
| 8.7 | Change `TREND_THRESHOLD` in `config.py` to 7, restart | Natural Language Processing (+6.5) becomes Stable; Computer Networks (-8.5) stays Declining | |
| 8.8 | Log in as an instructor, open `/student/trends` | 403 Access denied | |

## UserStory10QAT - Story 9: View Student Performance Trend (instructor)
Pre-requirement: historical grades for the course exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 9.1 | As `madina.serikova@sdu.edu.kz`, open Project Management | New **Trend** column with a badge and points change per student | |
| 9.2 | Click the *Declining* filter | Only Dana Kassymova and Nursultan Bekov; count in the filter label matches | |
| 9.3 | Click Nursultan's name | Chart with his 5 results (71 to 55) and the dashed class average; table with score, class average, difference | |
| 9.4 | Check summary tiles | Current grade 55%, Critical, trend Declining, attendance Limit exceeded | |
| 9.5 | Open a student that is not enrolled in the course (change the student id in the URL) | 404 | |
| 9.6 | Log in as `daniyar.omarov@sdu.edu.kz`, open Nursultan's URL in course 1 | 404 (not their course) | |
| 9.7 | Log in as a student, open the same URL | 403 Access denied | |

## UserStory5QAT - Story 10: Identify Courses Requiring Attention (student)
Pre-requirement: course performance data is available. Rule: a course needs attention when its risk is Medium or High
(see *Course risk* in the README).

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 10.1 | Log in as `aruzhan.zhumabayeva@sdu.edu.kz`, click *Study focus* | Banner "1 of 5 courses needs attention"; Computer Networks is **Priority 1** with reasons "Absences at 20% are close to the 30% limit" and "Results are declining (-8 pts)" | |
| 10.2 | Check the *Going well* section | Cloud Computing 91%, Database Systems 85%, Natural Language Processing 79%, Project Management 88% | |
| 10.3 | Log in as `nursultan.bekov@sdu.edu.kz`, open *Study focus* | "3 of 3 courses need attention"; order Cloud Computing, Project Management, Database Systems (highest points first); no *Going well* section | |
| 10.4 | Log in as `alikhan.sadykov@sdu.edu.kz`, open *Study focus* | Green banner "No course needs extra attention right now"; all courses under *Going well* | |
| 10.5 | Log in as `dias.kenzhebayev@sdu.edu.kz` | Database Systems and Natural Language Processing need attention; Cloud Computing (no grade) is under *Not enough data yet*, page does not crash | |
| 10.6 | Log in as a student with no enrolments (create one as admin) | Message that course performance data is unavailable; no error | |
| 10.7 | Change `GRADE_ON_TRACK` to 80 in `config.py`, restart, reopen as `aruzhan.zhumabayeva@sdu.edu.kz` | Natural Language Processing (79%) now also needs attention - rules come from config | |
| 10.8 | Log in as an instructor and open `/student/focus` | 403 Access denied; logged out -> redirected to login | |

## UserStory16QAT - Story 11: View Performance Across Courses (advisor)
Pre-requirement: performance data for multiple courses exists and the student is assigned to the advisor.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 11.1 | Log in as `aigul.nurgaliyeva@sdu.edu.kz`, open Aruzhan Zhumabayeva, click *Compare courses* | Tiles: average **83.8%**, strongest Cloud Computing **91%**, weakest Computer Networks **76%**, gap **15 pts** | |
| 11.2 | Check the bars | Five bars ordered 91, 88, 85, 79, 76 with a class-average tick on each | |
| 11.3 | Check the details table | Each course shows grade, class average, difference vs class, trend, attendance and risk; Computer Networks is Declining, Close to limit, Medium risk | |
| 11.4 | Check the two lists | *Stronger areas*: the four low-risk courses; *Areas requiring attention*: Computer Networks with its reasons | |
| 11.5 | Open Nursultan Bekov > *Compare courses* | Average **58.0%**, strongest Database Systems 61%, weakest Project Management 55%, gap 6 pts; all three courses under *Areas requiring attention*, *Stronger areas* empty | |
| 11.6 | Open Dias Kenzhebayev > *Compare courses* | Cloud Computing shows **Not posted**; tiles use only the 2 graded courses; page does not crash | |
| 11.7 | A student with a single graded course (create via admin) | Message "A comparison needs grades in at least two courses"; no misleading tiles | |
| 11.8 | Log in as `bakhyt.sarsenov@sdu.edu.kz` and open Nursultan's compare URL | 404 (not assigned). Madina Omarova's compare page opens | |
| 11.9 | Log in as a student or instructor and open a compare URL; open it logged out | 403 / redirected to login | |

## UserStory7QAT - Story 12: View My Academic Risk (student)
Pre-requirement: risk level can be calculated from the available academic data.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 12.1 | Log in as `aruzhan.zhumabayeva@sdu.edu.kz`, click *My risk* | Banner **Medium risk**; tiles High 0, Medium 1, Low 4, Not calculated 0 | |
| 12.2 | Check the table | Computer Networks is first with Medium risk and its two reasons; other rows "No warning signs" | |
| 12.3 | Log in as `nursultan.bekov@sdu.edu.kz` | Banner **High risk**; three High-risk courses, e.g. Project Management: grade 55% critical, absences over the limit, declining | |
| 12.4 | Log in as `alikhan.sadykov@sdu.edu.kz` | Banner **Low risk**, "no warning signs" message | |
| 12.5 | Log in as `dias.kenzhebayev@sdu.edu.kz` | Overall **High risk** (Database Systems); Cloud Computing shows **Cannot be calculated** / "No grade posted yet" | |
| 12.6 | Log in as a student with no enrolments, or one whose courses have no grade and no warning signs | Banner "Risk cannot currently be calculated" with the reason; no error | |
| 12.7 | Boundary: course with grade 70 and 20% absences -> Medium (1 point, close to limit); grade 69 -> Medium (2 points); grade 59 -> High (3 points) | Matches `RISK_POINTS` and thresholds | |
| 12.8 | Set `RISK_HIGH_AT` to 2 in `config.py`, restart, reopen as `aruzhan.zhumabayeva@sdu.edu.kz` | Computer Networks (2 points) becomes High; overall becomes High | |
| 12.9 | Check the *How risk is calculated* panel | Points and thresholds match `config.py` | |
| 12.10 | Open `/student/risk` as an instructor / logged out | 403 / redirected to login | |

## UserStory11QAT - Story 13: View At-Risk Students in My Course (instructor)
Pre-requirement: instructor is assigned to the course; student risk levels can be calculated.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 13.1 | Log in as `madina.serikova@sdu.edu.kz`, open Project Management, click the *At-risk students* tab | Tiles: 7 students, 2 at risk, 1 high, 1 medium. List shows Nursultan (**High risk**) first, then Dana (**Medium risk**) | |
| 13.2 | Read the *Why at risk* column for Nursultan | Reasons: grade 55% is critical, absences at 33% are over the 30% limit, results declining | |
| 13.3 | Click the *High risk* filter | Only Nursultan remains; *All at risk* brings Dana back | |
| 13.4 | Click Nursultan's name | Opens his results history for this course (story 9) | |
| 13.5 | Open Cloud Computing, *At-risk students* tab | Nursultan (High) and Timur (Medium) listed; a note says 1 student cannot be rated yet (Dias, no grade posted) and is not listed | |
| 13.6 | Compare with the *My courses* page | Each course card shows an *N at risk* badge equal to the list size (PM 2, DB 2, CC 2) | |
| 13.7 | Scenario 2: make nobody at risk (e.g. raise grades and mark everyone present in a test course), open the tab | Green message "No students are currently at risk in this course"; no table | |
| 13.8 | Change `RISK_HIGH_AT` or `RISK_POINTS` in `config.py`, restart, reopen the tab | High / medium counts follow the new rules | |
| 13.9 | Log in as `madina.serikova@sdu.edu.kz`, open `/instructor/courses/4/at-risk` (course of the other instructor) | 404, no student data shown | |
| 13.10 | Log in as a student or advisor and open `/instructor/courses/1/at-risk`; open it while logged out | 403 Access denied; redirected to login | |

## UserStory13QAT - Story 14: View Students Exceeding Attendance Threshold (instructor)
Pre-requirement: attendance records exist; threshold configured (`ABSENCE_LIMIT_PCT` = 30%).

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 14.1 | Log in as `madina.serikova@sdu.edu.kz`, open Project Management, click the *Over absence limit* tab | Threshold tile 30% of 15 semester classes; 1 student over: Nursultan, 5 of 15 absent (33.3%), 1 absence over the allowed 4 | |
| 14.2 | Check that Dana (3 of 15 = 20%) is not listed | Not in the table; the *Close to threshold* tile counts her | |
| 14.3 | Boundary: a student with 4 absences (26.7%) and then 5 absences (33.3%) out of 15 semester classes | At 4 the student is not listed; at 5 the student is listed (1 over the allowed 4). Change `SEMESTER_CLASSES` to 10 and 3 absences (exactly 30%) must still not be listed | |
| 14.4 | Open Computer Networks as `daniyar.omarov@sdu.edu.kz` | Only Timur (5 of 15, 1 over the allowed 4). Dana (4 of 15 = 26.7%) is counted as *close* and is not listed | |
| 14.5 | Compare with the *Attendance* tab (status *Limit exceeded*) | Same students and the same absence counts | |
| 14.6 | Scenario 2: course where nobody is over the threshold | Green message "No students exceed the absence threshold"; no table | |
| 14.7 | Save attendance for a new class date so a listed student attends | Student's absence rate drops; reopen the tab to see the updated list | |
| 14.8 | Change `ABSENCE_LIMIT_PCT` to 20 in `config.py`, restart | Threshold tile shows 20%; more students listed | |
| 14.9 | Open `/instructor/courses/4/attendance-threshold` as `madina.serikova@sdu.edu.kz` | 404 | |
| 14.10 | Open the page as a student or advisor; open it while logged out | 403 Access denied; redirected to login | |

## UserStory17QAT - Story 15: View Student Overall Risk (advisor)
Pre-requirement: risk calculation is available (same rules as story 12) and the student is assigned to the advisor.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 15.1 | Log in as `aigul.nurgaliyeva@sdu.edu.kz`, open *My students* | New **Risk** column: Nursultan, Timur, Dias **High risk**; Aruzhan, Dana **Medium risk** | |
| 15.2 | Open Nursultan Bekov | Banner **High risk** with "3 high, 0 medium, 0 low" and a link *See the risk factors* | |
| 15.3 | Open Aruzhan Zhumabayeva | Banner **Medium risk** (Computer Networks only) | |
| 15.4 | Log in as `bakhyt.sarsenov@sdu.edu.kz`, open *My students* | Alikhan, Madina, Saltanat, Aigerim Low; Yerlan High (Computer Networks) | |
| 15.5 | Open a student with no grade and no warning sign (create one as admin and enroll in a course) | Banner **Cannot be calculated** with the reason; no error | |
| 15.6 | Open another advisor's student URL; open as student; open logged out | 404 / 403 / redirected to login | |

## UserStory18QAT - Story 16: View Risk Factors (advisor)
Pre-requirement: risk analysis is complete and indicators exist. Rule: points come from `RISK_POINTS` in `config.py`.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 16.1 | As `aigul.nurgaliyeva@sdu.edu.kz` open Nursultan Bekov > *Risk factors* | Banner **High risk**; tiles High 3, Medium 0; *Key contributing factors* ranked with the biggest first | |
| 16.2 | Check the Project Management card | Grade 55% (3 / 3), Attendance **5 of 15 classes absent (33%)** (3 / 3), Trend 68% to 57% (-12 pts, 1 / 1); total 7 points, High risk | |
| 16.3 | Check that each factor shows its data and the rule | Every row has value, explanation ("Critical: below 40%", "Over the 30% limit (4 absences allowed): retake") and a points bar | |
| 16.4 | Open Aruzhan Zhumabayeva > *Risk factors* | Medium risk; only Computer Networks contributes: Attendance 3 of 15 (1 / 3) and Trend declining (1 / 1) = 2 points | |
| 16.5 | Open Dias Kenzhebayev > *Risk factors* | Notice **Some risk factors are unavailable**: grade "Not posted" and trend in Cloud Computing; the level uses only existing data; no crash | |
| 16.6 | Open `bakhyt.sarsenov@sdu.edu.kz` > Alikhan Sadykov > *Risk factors* | Low risk; message "No contributing risk factors" | |
| 16.7 | Compare the factor points with the course risk level on *Compare courses* (story 11) and *My risk* (student) | Same points and level everywhere | |
| 16.8 | Change `RISK_POINTS["grade_critical"]` to 2 in `config.py`, restart, reopen Nursultan | Grade factor shows 2 / 2 and totals follow the new rules | |
| 16.9 | Open Nursultan's risk URL as `bakhyt.sarsenov@sdu.edu.kz`; as a student; logged out | 404 / 403 / redirected to login | |

## UserStory8QAT - Story 17: Receive Performance Warning (student)
Pre-requirement: warning rules are configured (`STUDENT_WARNINGS`). Rules: grade below 40% = critical (40-59% = medium), absences over 30% of 15 classes = critical, absences 20% up to the limit = early warning.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 17.1 | Log in as `aruzhan.zhumabayeva@sdu.edu.kz` | Menu item **Warnings** with a red badge 1; dashboard banner "1 new warning" | |
| 17.2 | Open *Warnings* | 1 active warning: **Close to the absence limit in Computer Networks** (3 of 15 classes, 20%, "You can miss 1 more class"), badge *Early warning*, tag *New* | |
| 17.3 | Click *Mark as read* (or *Mark all as read*) | Tag *New* becomes *Read*, menu badge disappears, the warning stays listed | |
| 17.4 | Log in as `nursultan.bekov@sdu.edu.kz`, open *Warnings* | 5 active warnings, critical first: Critical grade in Project Management and Cloud Computing; Absence limit exceeded in all three courses (e.g. 5 of 15 = 33%, "you must retake") | |
| 17.5 | Log in as `alikhan.sadykov@sdu.edu.kz`, open *Warnings* | "No warnings right now"; no badge; no warning was created for non-critical data | |
| 17.6 | Log in as `dias.kenzhebayev@sdu.edu.kz` | Warnings only for Natural Language Processing and Database Systems (3 of 15 absent); Cloud Computing (no grade, 2 absences) gives none; no crash | |
| 17.7 | Boundary (as instructor, Project Management): add 3 classes with Aruzhan absent. She has 4 of 15 absent (26.7%) | New early warning for Project Management appears (still allowed, "One more absence means a retake") | |
| 17.8 | Escalation: make Aruzhan's 5th absence | Early warning moves to *Earlier warnings*; new **critical** *Absence limit exceeded in Project Management* is listed first and unread | |
| 17.9 | Fix the data (mark her present again) | The critical warning is closed and appears under *Earlier warnings* with the status *Resolved*; no duplicate active warnings | |
| 17.10 | Remove `absence_warning` from `STUDENT_WARNINGS` in `config.py`, restart | Early warnings stop being created; critical ones stay | |
| 17.11 | Submit *Mark as read* without the anti-forgery token | "Request expired" (400), nothing changes | |
| 17.12 | Open `/student/warnings` as an instructor / logged out | 403 / redirected to login | |

## UserStory19QAT - Story 18: Receive High-Risk Student Alert (advisor)
Pre-requirement: risk monitoring is active (`ADVISOR_ALERT_LEVELS` = High).

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 18.1 | Log in as `aigul.nurgaliyeva@sdu.edu.kz` | Menu item **Alerts** with badge 3; banner on *My students* naming the students | |
| 18.2 | Open *Alerts* | 3 critical alerts: Nursultan (3 of 3 courses), Timur (Computer Networks and NLP), Dias (Database Systems), each with the reasons and a *See risk factors* link | |
| 18.3 | Check that Aruzhan and Dana (Medium risk) have no alert | Not listed | |
| 18.4 | Click *Mark as read* on one alert, then *Mark all as read* | Badge decreases, then disappears; alerts stay listed as *Read* | |
| 18.5 | Click *See risk factors* | Opens the story 16 page for that student | |
| 18.6 | Log in as `bakhyt.sarsenov@sdu.edu.kz` | One alert: Yerlan Tulegenov (Computer Networks, grade 69% + absences 20%); none of advisor 1's students appear | |
| 18.7 | Condition clears: as `madina.serikova@sdu.edu.kz` open Database Systems > *Marks*, save a new assessment dated today with 90 for Dias Kenzhebayev, then reopen *Alerts* as `aigul.nurgaliyeva@sdu.edu.kz` | Dias's overall risk drops to Medium; his alert moves to *Earlier alerts* (resolved) and the badge count decreases | |
| 18.8 | Condition returns | A **new** unread alert is created | |
| 18.9 | Scenario 2: advisor whose students are all Low/Medium (e.g. create an advisor with only Alikhan) | "No high-risk students"; no alert generated; no badge | |
| 18.10 | Set `ADVISOR_ALERT_LEVELS = ("high", "medium")` and restart | Medium-risk students also create alerts | |
| 18.11 | Admin deletes a student with alerts | The alerts disappear with the student; the advisor's page still opens | |
| 18.12 | Open `/advisor/alerts` as a student / instructor / logged out; post *Mark as read* without token | 403 / 403 / redirect; 400 | |

## UserStory14QAT - Story 19: Send Warning or Support Message (instructor and student)
Pre-requirement: the student is enrolled in the instructor's course and messaging is available (`MESSAGING_ENABLED = True`).

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 19.1 | Log in as `madina.serikova@sdu.edu.kz`, open Project Management > *Messages* | Form with student, type, subject and message; empty list "You have not sent any message" | |
| 19.2 | Open *Over absence limit*, click *Send warning* next to Nursultan | *Messages* tab opens with Nursultan selected and a suggested attendance warning text | |
| 19.3 | Press *Send message* | Green "Message delivered to Nursultan Bekov"; the list shows the message as *Delivered*, "not read yet" | |
| 19.4 | Log in as `nursultan.bekov@sdu.edu.kz` | Menu item **Messages** with a red badge; dashboard banner "1 new message" | |
| 19.5 | Open *Messages*, click *Mark as read* | Tag *New* becomes *Read*, badge disappears; the instructor's list now says "read <time>" | |
| 19.6 | Scenario 2: set `MESSAGING_ENABLED = False`, restart, send a message to Nursultan | Red message "The message was NOT delivered ... messaging service is not available"; typed text is kept; the list shows *Not delivered* with the reason | |
| 19.7 | Open Nursultan's *Messages* after 19.6 | The failed message is not there; no new badge | |
| 19.8 | Leave the subject empty or write fewer than 10 characters | Error list, nothing sent | |
| 19.9 | Send without choosing a student | "Choose a student from this course" | |
| 19.10 | Change the student id in the request to a student who is not in this course | Refused ("Choose a student from this course"), nothing sent | |
| 19.11 | As `madina.serikova@sdu.edu.kz` open `/instructor/courses/4/messages` (the other instructor's course) | 404 | |
| 19.12 | Open `/instructor/courses/1/messages` as a student; submit the form without the anti-forgery token | 403; "Request expired" (400) | |
| 19.13 | Write `<b>x</b>` in the message and send | The student sees the text literally, no formatting | |

## UserStory20QAT - Story 20: Record Academic Support Action (advisor)
Pre-requirement: the student exists and is assigned to the advisor.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 20.1 | Log in as `aigul.nurgaliyeva@sdu.edu.kz`, open Nursultan > *Support history* | Form and two earlier interventions (newest first) with the advisor's name | |
| 20.2 | Choose *Meeting with student*, today's date, details "Agreed attendance plan", save | "Support action saved"; it is first in the list, for Nursultan, with the correct type, date and text | |
| 20.3 | Scenario 2: leave *What was done* empty (or under 10 characters), save | "Nothing was saved" with the reason; the list is unchanged | |
| 20.4 | No type chosen / no date | Refused with a message; nothing saved | |
| 20.5 | Date in the future | "cannot be in the future"; nothing saved | |
| 20.6 | After a refusal | The typed values stay in the form | |
| 20.7 | Open `/advisor/students/<Madina's id>/support` as `aigul.nurgaliyeva@sdu.edu.kz` | 404 (belongs to the other advisor) | |
| 20.8 | Open the page as a student / logged out; post without the token | 403 / login; 400 | |
| 20.9 | Admin deletes the advisor | Confirmation page mentions the support actions; after deleting they stay in the student's history as "former advisor" | |

## UserStory21QAT - Story 21: Generate Student Performance Report (advisor)
Pre-requirement: the student is assigned to the advisor.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 21.1 | As `aigul.nurgaliyeva@sdu.edu.kz` click *Performance report* on Nursultan | Sections 1-5: summary (overall risk High), grades and attendance per course, trends, risk with reasons, support history and instructor messages | |
| 21.2 | Compare the report with *Monitor student*, *Risk factors* and *Support history* | The grades, attendance, risk and actions are identical | |
| 21.3 | Scenario 2: open Dias Kenzhebayev's report | "Some data is missing" lists Cloud Computing: grade not posted, trend not available (no history), risk cannot be calculated | |
| 21.4 | Same report, grades table | Cloud Computing grade shows *Not available* (not 0%); average grade says "Based on 2 of 3 courses" | |
| 21.5 | Report of a student without support actions | Section 5 says "Not available: no support action has been recorded" and the missing-data box mentions it | |
| 21.6 | As admin create a student for this advisor without enrollments, open the report | "The report cannot be generated"; no summary or figures | |
| 21.7 | Press *Print / save as PDF* | Print view without menu and buttons | |
| 21.8 | Open another advisor's student report; open as student / logged out | 404; 403 / login | |

## UserStory22QAT - Story 22: Manage Users (admin)
Pre-requirement: admin logged in (`admin@sdu.edu.kz`, or the **Admin** button on the login page).

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 22.1 | Open *Users* | All accounts with role badge and details; the admin row has no Delete link | |
| 22.2 | *Add user*: Student "Test Student", `test.student@sdu.edu.kz`, password `secret1`, choose an advisor | Success message; user appears in the list with that advisor | |
| 22.3 | Log out, log in as `test.student@sdu.edu.kz` / `secret1` | Student dashboard opens (empty but no error) | |
| 22.4 | Add a user with an e-mail that already exists (also try different upper/lower case) | Rejected: "already used" | |
| 22.5 | Add a user with an empty name, invalid e-mail and a 3-character password | All three errors shown, nothing saved | |
| 22.6 | Edit the test student: change the name and set a new password `secret2` | Name changes; old password no longer works, `secret2` works. The role cannot be changed | |
| 22.7 | Edit and leave the password empty | Existing password still works | |
| 22.8 | Delete `madina.serikova@sdu.edu.kz` | Blocked page lists Project Management, Database Systems, Cloud Computing with links; no delete button | |
| 22.9 | Reassign those 3 courses to another instructor, then delete the instructor | Confirmation page, then the instructor is deleted; the courses remain | |
| 22.10 | Delete Nursultan Bekov | Warning: 3 enrollments, 36 attendance records, 15 assessment results; after confirming he is gone from the list, the advisor's list and all course pages | |
| 22.11 | Delete an advisor with students | Warning that students stay without an advisor; students remain, shown as "No advisor" | |
| 22.12 | Try to delete the admin account (open `/admin/users/<admin id>/delete`) | Refused: cannot be deleted | |
| 22.13 | Check *Add user* role list | Only Student, Instructor, Academic Advisor (no second admin) | |

## UserStory23QAT - Story 23: Manage Courses and Instructors (admin)
Pre-requirement: admin logged in; instructor accounts exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 23.1 | *Create course*: `SE 401`, "Software Engineering", pick an instructor | Course listed with that instructor and 0 students | |
| 23.2 | Log in as that instructor | The new course is in *My courses* | |
| 23.3 | Create a course with code `pm 301` (existing code, different case) | Rejected: code already used | |
| 23.4 | Create a course with empty code or name | Both errors shown | |
| 23.5 | In the table pick another instructor and click *Assign* | Success message; the new instructor sees the course, the old one no longer does | |
| 23.6 | Choose *Not assigned* and click *Assign* | Course has no instructor; no instructor sees it | |
| 23.7 | Edit a course (code, name, instructor) | Changes saved and visible everywhere | |
| 23.8 | Delete Cloud Computing | Warning: enrollments, 12 class sessions, attendance records, results; after confirming, the course disappears for students and instructor | |

## UserStory24QAT - Story 24: Manage Enrollments (admin)
Pre-requirement: admin logged in; students and courses exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 24.1 | *Enrollments* > enroll the test student in Software Engineering | Success message; row appears | |
| 24.2 | Log in as the student; check *My courses*, *My attendance*, *My trends* | Course shown with grade N/A and no attendance; no errors | |
| 24.3 | Log in as the instructor, open the course | The student is listed with grade N/A | |
| 24.4 | Enroll the same student in the same course again | Rejected: already enrolled | |
| 24.5 | Use the course filter | Only that course's enrollments are shown | |
| 24.6 | Click *Unenroll* for Aruzhan in Project Management | Warning: grade 88%, 12 attendance records, 5 assessment results; nothing is deleted until *Unenroll* is confirmed | |
| 24.7 | Click *Cancel* | Nothing changed | |
| 24.8 | Confirm the unenroll | Aruzhan now has 4 courses; her other courses keep their grades, attendance and trends | |
| 24.9 | Unenroll the test student (nothing recorded yet) | Page says nothing has been recorded; unenrolled without data loss | |

## UserStory25QAT - Story 25: Assign Advisors to Students (admin)
Pre-requirement: admin logged in; student and advisor accounts exist.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 25.1 | Open *Advisor assignments* | All students; those without an advisor are listed first | |
| 25.2 | Assign an advisor to the test student | Success message; status "Assigned" | |
| 25.3 | Log in as that advisor | The student appears in *My students* | |
| 25.4 | Change the student to the other advisor | First advisor no longer sees the student (opening the URL gives 404); the second does | |
| 25.5 | Choose *No advisor* and save | Student shows "No advisor"; no advisor sees them | |

## Sprint 8 - Course topics and missed-class notifications
Pre-requirement: instructor and student (enrolled in the course) accounts; the demo data has a plan for every course.

| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 26.1 | Instructor: course > *Topics* | 15 weeks listed with topic, number of materials and class dates | |
| 26.2 | Open an empty or existing week, change the title, save | "Week N topic saved"; overview shows the new title | |
| 26.3 | Save a topic with an empty title | Error message, nothing saved | |
| 26.4 | Add a material as a link (https://...) | Listed under *Materials* | |
| 26.5 | Add a link such as `javascript:alert(1)` or a link and a file together | Rejected with a message | |
| 26.6 | Upload a .pdf, then try a .exe | PDF added and downloadable; .exe refused | |
| 26.7 | Remove a material / remove the week's topic | Removed; the file is deleted from `uploads/` | |
| 26.8 | Log in as another instructor, open the course's topics URL | 404 | |
| 27.1 | Instructor: *Attendance*, pick a date, check the *Topic covered* week, mark a student absent, save | Message says N absent students were told which topic they missed | |
| 27.2 | Student (absent): open *Messages* | New "Missed class" message with week, topic, description and materials | |
| 27.3 | Save the same class again | The student still has only one message for that class | |
| 27.4 | Mark a week with no topic, save, then add the topic | First the message says the topic is not published yet; after adding it the same message shows topic and materials | |
| 27.5 | Change the student to present and save | The unread missed-class message disappears | |
| 27.6 | Set `NOTIFY_ABSENCE = False` and save attendance | No message is sent | |
| 28.1 | Student: *My courses* > *Weekly topics and materials* | 15 weeks; missed weeks marked, attended weeks marked, future weeks "Upcoming" | |
| 28.2 | Student: *My attendance* > a course | Class table has a Topic column | |
| 28.3 | Student not enrolled in the course opens its topics URL or a material download | 404 | |

## Sprint 8b - Profile and course page sections
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| P.1 | Any role: click the name at the top right, then *Edit name and photo* (or click your name in the sidebar) | *My profile* page opens | |
| P.2 | Change the name (extra spaces inside) and save | "Your name was updated"; trimmed name shows in the top bar and sidebar | |
| P.3 | Save a 1-letter name or an empty name | Error message, name unchanged | |
| P.4 | Upload a PNG/JPG photo | "Your photo was updated"; photo shows in top bar, sidebar and profile page | |
| P.5 | Upload a text file renamed to .png, or an image over 2 MB | Refused with a message; old photo kept | |
| P.6 | Upload a second photo | It replaces the first; the old file is deleted from `uploads/avatars/` | |
| P.7 | *Remove photo* | The initial letter is shown again | |
| P.8 | Open `/profile` while logged out | Redirected to login | |
| S.1 | Instructor: open a course | Two large choices: *Students* and *Course content*; only *Students* shows the six tabs | |
| S.2 | Click *Course content* | The 15-week topic list; Students tabs are hidden | |
| S.3 | Open a week | Topic on the left, materials and *Add a material* on the right (one column on a phone) | |

## Admin access control and security
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| A.1 | Log in as a student, instructor or advisor and open `/admin/users` | 403 Access denied (all four admin pages) | |
| A.2 | Open `/admin/users` while logged out | Redirected to login | |
| A.3 | Submit an admin form without the hidden anti-forgery token (e.g. remove it in the browser tools) | "Request expired" page (400), nothing changes | |
| A.4 | Stop and restart the app after adding data as admin | Added users/courses are still there (no rebuild) | |


## Regression (Sprint 1)
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| 1.1 | Wrong password | "Invalid email or password" message, no session | |
| 1.2 | Valid student / instructor login | Student -> dashboard, instructor -> My courses | |
| 1.3 | Logout, then open a protected URL | Redirected to login | |
| 2.1 | Student dashboard values | Average grade and course count match *My courses*; attendance matches *My attendance* | |
| 3.1 | *My courses* | Grade and attendance per course; unavailable values show N/A / Unavailable | |


## Prefinal / final grading plan and forecast (added)

| ID | Steps | Expected result |
|----|-------|-----------------|
| GP-1 | Instructor > Marks: save "Quiz 1", period Prefinal, weight 10 | Saved; Grading plan shows Prefinal 10% of 60% planned |
| GP-2 | Prefinal has 50% used. Save a Prefinal assessment with weight 10.01 | Refused (400) with a message that at most 10% is left; nothing saved |
| GP-3 | Save a Final assessment with weight 40, then another Final assessment with weight 1 | First is saved, second is refused: the course can never pass 100% |
| GP-4 | Edit a saved 20% Midterm and raise it to 20% again / lower it | Accepted: the assessment being edited does not count against itself |
| GP-5 | Record 2 midterms, 2 quizzes and 2 assignments in Prefinal (total up to 60%) | All saved; any number and mix of assessments is allowed within the cap |
| GP-6 | Student > Grade forecast | Each course shows a Prefinal and a Final column with the expected result and chance of being on track |
| GP-7 | Student > Grade forecast > Open a course | Prefinal and Final cards show points earned, expected result, score needed on the rest and chance for every target; period points add up to the course grade |
| GP-8 | Move the "Final" what-if slider | Only the Final result and the course grade change; the Prefinal result stays the same |
| GP-9 | Prefinal fully graded (60%) | Prefinal card shows the exact result ("Everything in this part is graded") and the Final card still forecasts |
