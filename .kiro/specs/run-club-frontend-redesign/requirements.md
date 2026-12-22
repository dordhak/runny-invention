# Requirements Document

## Introduction

This feature redesigns the frontend of the Pacemakers Run Club Flask app. The redesign delivers a shared stylesheet (`static/style.css`) and updated Jinja2 templates for the home, check-in, leaderboard, and pace group pages. The visual style is athletic: dark navy, crisp white, and orange/green accents. The design is mobile-friendly and accessible.

Scope is limited to `templates/` and `static/style.css`. The files `app.py`, `main.py`, `runners_list.json`, and `sessions_list.json` are not modified. All Flask routes and Jinja2 variable names stay as they are.

Two discrepancies between the workspace rules and the current code affect this work:

- `app.py` registers the pace group route as `/pace-groups` and renders `pace-groups.html`. The workspace rules name the route `/pace-group` and the template `pace_group.html`. Because `app.py` cannot change, the pace group template must keep the filename `pace-groups.html` and the navigation link must target `/pace-groups`. A link to `/pace-group` would return a 404.
- `app.py` renders `checkin.html` with `error` on a 200 status for the "already checked in today" case and 400 for validation errors. The template treats both identically.

## Glossary

- **Frontend**: The set of Jinja2 templates in `templates/` and the stylesheet `static/style.css`.
- **Stylesheet**: The file `static/style.css`, loaded by every template through `{{ url_for('static', filename='style.css') }}`.
- **Site_Header**: The navigation header shared by all four pages, containing the club name and links to Home, Check In, Leaderboard, and Pace Groups.
- **Home_Page**: The template `templates/index.html`, rendered at `/` with variable `total_runners`.
- **Checkin_Page**: The template `templates/checkin.html`, rendered at `/checkin`, with optional variable `error`.
- **Leaderboard_Page**: The template `templates/leaderboard.html`, rendered at `/leaderboard` with list `runners`, sorted by `total_km` descending.
- **Pace_Group_Page**: The template `templates/pace-groups.html`, rendered at `/pace-groups` with variables `today`, `total`, `fast`, `medium`, and `slow`.
- **Pace_Card**: A card-styled section on the Pace_Group_Page that lists the runners of one pace group (Fast, Medium, or Slow).
- **Pacer_Badge**: A visible `[PACER]` label shown next to a runner whose `r.get('pacer', False)` value is true.
- **Error_Banner**: A visually distinct message region on the Checkin_Page that displays the `error` variable.
- **TP_ID**: The runner's student identifier, stored in the `tp_id` field.
- **Palette**: The color set of dark navy, white, orange accent, and green accent defined as CSS custom properties in the Stylesheet.
- **Mobile_Viewport**: A viewport width of 360 px to 600 px.
- **Desktop_Viewport**: A viewport width of 900 px or more.

## Requirements

### Requirement 1: Shared Stylesheet and Palette

**User Story:** As a runner, I want every page to look consistent, so that the club site feels like one product.

#### Acceptance Criteria

1. THE Stylesheet SHALL exist at `static/style.css`.
2. THE Stylesheet SHALL define the Palette as CSS custom properties, with dark navy as the page header and primary surface color, white as the content background color, orange as the primary accent color, and green as the secondary accent color.
3. THE Frontend SHALL load the Stylesheet in each of the four templates through `{{ url_for('static', filename='style.css') }}` in a `<link rel="stylesheet">` element.
4. THE Frontend SHALL use plain HTML and CSS, with no JavaScript framework, CSS framework, or build step.
5. THE Stylesheet SHALL set a text-to-background contrast ratio of at least 4.5:1 for body text and at least 3:1 for large text and interactive component boundaries.

### Requirement 2: Consistent Navigation Header

**User Story:** As a runner, I want the same navigation on every page, so that I can move between pages without going back to the home page.

#### Acceptance Criteria

1. THE Frontend SHALL render the Site_Header at the top of the Home_Page, Checkin_Page, Leaderboard_Page, and Pace_Group_Page.
2. THE Site_Header SHALL contain a `<header>` landmark with a `<nav>` element that has an `aria-label` attribute.
3. THE Site_Header SHALL contain links to `/`, `/checkin`, `/leaderboard`, and `/pace-groups`.
4. WHILE a page is displayed, THE Site_Header SHALL mark the link to that page with `aria-current="page"` and a distinct visual style.
5. WHILE the viewport is a Mobile_Viewport, THE Site_Header SHALL display the navigation links without horizontal page scrolling.
6. THE Frontend SHALL place the page content of each template inside a `<main>` landmark.

### Requirement 3: Home Page

**User Story:** As a visitor, I want a welcoming home page, so that I can see club size and reach the main actions quickly.

#### Acceptance Criteria

1. THE Home_Page SHALL display the club name "Pacemakers Run Club" in an `<h1>` element.
2. THE Home_Page SHALL display the value of `total_runners` with a text label identifying it as the number of registered runners.
3. THE Home_Page SHALL provide links to `/checkin`, `/leaderboard`, and `/pace-groups`, each styled as a call-to-action button or card.
4. WHEN `total_runners` equals 0, THE Home_Page SHALL display the number 0 without hiding the call-to-action links.

### Requirement 4: Check-In Form

**User Story:** As a runner, I want a clear check-in form, so that I can register my run in a few taps on my phone.

#### Acceptance Criteria

1. THE Checkin_Page SHALL render a `<form>` with `method="post"` that submits the fields `tp_id`, `name`, `pace_choice`, and `distance`.
2. THE Checkin_Page SHALL associate a visible `<label>` with each form field through matching `for` and `id` attributes.
3. THE Checkin_Page SHALL render `pace_choice` as a control offering exactly the values `Fast`, `Medium`, and `Slow`.
4. THE Checkin_Page SHALL render `distance` as a control that accepts whole numbers from 1 to 5, with `min="1"`, `max="5"`, and `step="1"` when a number input is used.
5. THE Checkin_Page SHALL mark `tp_id`, `pace_choice`, and `distance` with the `required` attribute.
6. THE Checkin_Page SHALL provide hint text stating that a new runner must enter a name and that the TP_ID starts with "tp".
7. THE Checkin_Page SHALL provide a submit button labeled "Check In".
8. WHILE the viewport is a Mobile_Viewport, THE Checkin_Page SHALL display form fields at the full width of the form container with a touch target height of at least 44 px.

### Requirement 5: Error Banner

**User Story:** As a runner, I want clear error messages, so that I know what to correct after a failed check-in.

#### Acceptance Criteria

1. IF the `error` variable has a value, THEN THE Checkin_Page SHALL display the Error_Banner containing the text of `error`.
2. IF the `error` variable has no value, THEN THE Checkin_Page SHALL omit the Error_Banner from the rendered HTML.
3. THE Error_Banner SHALL use `role="alert"` so that assistive technology announces the message.
4. THE Error_Banner SHALL use a color treatment that is distinct from the page background and keeps a text contrast ratio of at least 4.5:1.
5. THE Error_Banner SHALL be placed above the form fields.

### Requirement 6: Leaderboard Table

**User Story:** As a runner, I want to see the all-time rankings, so that I can compare my kilometers with other members.

#### Acceptance Criteria

1. THE Leaderboard_Page SHALL loop over `runners` in the order provided and render one table row per runner.
2. THE Leaderboard_Page SHALL render each row with the rank (starting at 1), the runner `name`, `total_km`, and `session`.
3. THE Leaderboard_Page SHALL render the table with a `<caption>` and `<th scope="col">` header cells for Rank, Name, Total km, and Sessions.
4. THE Leaderboard_Page SHALL apply a distinct highlight style to rows with rank 1, 2, and 3.
5. THE Leaderboard_Page SHALL convey rank highlights with text or an accessible label in addition to color.
6. WHILE the viewport is a Mobile_Viewport, THE Leaderboard_Page SHALL keep the table readable without horizontal scrolling of the full page, by using a scrollable wrapper or a compact layout.
7. IF `runners` is empty, THEN THE Leaderboard_Page SHALL display a message stating that no runners have checked in yet, in place of the table.
8. THE Leaderboard_Page SHALL omit the TP_ID of every runner from the rendered HTML.

### Requirement 7: Pace Group Cards

**User Story:** As a runner, I want to see today's pace groups, so that I can find the group that matches my pace.

#### Acceptance Criteria

1. THE Pace_Group_Page SHALL display the value of `today` and the value of `total` with text labels.
2. THE Pace_Group_Page SHALL render one Pace_Card each for the Fast group (`fast`), the Medium group (`medium`), and the Slow group (`slow`).
3. THE Pace_Group_Page SHALL show in each Pace_Card a heading with the group name, the group headcount, and the list of runner names.
4. THE Pace_Group_Page SHALL give each Pace_Card a distinct accent color from the Palette, and the group name SHALL remain in the heading text so that color is not the only identifier.
5. WHEN `r.get('pacer', False)` is true for a runner, THE Pace_Group_Page SHALL display the Pacer_Badge with the text `[PACER]` next to the runner name.
6. IF a pace group list is empty, THEN THE Pace_Group_Page SHALL display a message in that Pace_Card stating that no runners are in the group today.
7. WHILE the viewport is a Mobile_Viewport, THE Pace_Group_Page SHALL stack the Pace_Cards in a single column.
8. WHILE the viewport is a Desktop_Viewport, THE Pace_Group_Page SHALL arrange the Pace_Cards in three columns.
9. THE Pace_Group_Page SHALL omit the TP_ID of every runner from the rendered HTML.
10. THE Pace_Group_Page SHALL reside in `templates/pace-groups.html`, matching the template name rendered by `app.py`.

### Requirement 8: Accessibility

**User Story:** As a runner who uses a keyboard or screen reader, I want accessible pages, so that I can use every feature.

#### Acceptance Criteria

1. THE Frontend SHALL declare `lang="en"` on the `<html>` element and provide a unique, descriptive `<title>` in each template.
2. THE Frontend SHALL render exactly one `<h1>` element per page and use heading levels in sequence.
3. WHEN an interactive element (link, button, input, select) receives keyboard focus, THE Stylesheet SHALL display a focus outline of at least 2 px with a contrast ratio of at least 3:1 against adjacent colors.
4. THE Frontend SHALL provide a "Skip to main content" link as the first focusable element on each page.
5. WHERE the user agent sets `prefers-reduced-motion: reduce`, THE Stylesheet SHALL disable transitions and animations.

### Requirement 9: Responsive Layout

**User Story:** As a runner using a phone, I want pages that fit my screen, so that I can use the site at the track.

#### Acceptance Criteria

1. THE Frontend SHALL include `<meta name="viewport" content="width=device-width, initial-scale=1">` in each template.
2. WHILE the viewport is a Mobile_Viewport, THE Frontend SHALL display every page without horizontal page scrolling.
3. THE Stylesheet SHALL set a base body font size of at least 16 px.
4. WHILE the viewport is a Desktop_Viewport, THE Stylesheet SHALL limit the main content width to a maximum of 1100 px and center the content.

### Requirement 10: Preservation of Backend Contract

**User Story:** As the club developer, I want the redesign to leave the backend untouched, so that existing behavior keeps working.

#### Acceptance Criteria

1. THE Frontend SHALL limit file changes to `static/style.css` and the four files in `templates/`.
2. THE Frontend SHALL use the Jinja2 variable names `total_runners`, `error`, `runners`, `today`, `total`, `fast`, `medium`, and `slow` exactly as `app.py` supplies them.
3. THE Checkin_Page SHALL submit the form to `/checkin` using the field names `tp_id`, `name`, `pace_choice`, and `distance`.
4. THE Frontend SHALL escape all runner-supplied values with Jinja2 autoescaping and SHALL NOT use the `|safe` filter on runner-supplied values.
5. THE Frontend SHALL link to the pace group page at `/pace-groups`, the route registered in `app.py`.
