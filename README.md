Homeroom Heroes
Homeroom Heroes is a web application designed to help teachers get the supplies and support they need by connecting them with a supportive community. The platform features a daily "Teacher of the Day" to highlight a different educator each day and a spotlight on districts or counties once a week or month.

Features
Teacher of the Day: A random teacher is selected daily and featured on the homepage.

Teacher Profiles: Teachers can create and manage a profile to share their story and wishlist.

User Authentication: Secure login and registration for teachers.

District and County Spotlights: Weekly and monthly spotlights on schools and districts.

## Checks

`tools/lint.sh` runs every linter (CI runs it before the tests; a failure stops the
deploy). Each message says what to write instead. `tools/lint.sh path/to/file` checks
one file. Claude Code runs it after every edit through `.claude/settings.json`; other
AI tools should be told to run it after editing. Install the linters with
`pip install -r requirements-dev.txt`.
