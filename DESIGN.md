---
name: AI Profile Hub
description: A compact native workspace for client-specific AI profiles.
colors:
  light-canvas: "#F5F6F8"
  light-surface: "#FFFFFF"
  light-text: "#202631"
  light-muted: "#596474"
  light-border: "#D7DDE5"
  light-accent: "#2458B8"
  light-selected: "#E2EBFC"
  dark-canvas: "#15191F"
  dark-surface: "#1D232C"
  dark-text: "#EEF1F6"
  dark-muted: "#B0BAC8"
  dark-border: "#394352"
  dark-accent: "#8DB7FF"
  dark-selected: "#2C4264"
  light-success: "#14683A"
  light-warning: "#7D5200"
  light-danger: "#A8211A"
  dark-success: "#8EE0A8"
  dark-warning: "#F4C97A"
  dark-danger: "#FF9E9E"
typography:
  heading:
    fontSize: "22px"
    fontWeight: 600
  section:
    fontSize: "18px"
    fontWeight: 600
  body:
    fontSize: "14px"
rounded:
  field: "4px"
  control: "6px"
spacing:
  control-y: "1px"
  field: "6px"
  small: "8px"
  control-x: "10px"
  compact: "12px"
  regular: "16px"
  panel: "20px"
  page: "24px"
  form-top: "28px"
  wide: "32px"
components:
  button-light:
    backgroundColor: "{colors.light-surface}"
    textColor: "{colors.light-text}"
    rounded: "{rounded.control}"
    padding: "1px 10px"
  button-primary-light:
    backgroundColor: "{colors.light-accent}"
    textColor: "{colors.light-surface}"
    rounded: "{rounded.control}"
    padding: "1px 10px"
  button-hover-light:
    backgroundColor: "{colors.light-selected}"
  button-dark:
    backgroundColor: "{colors.dark-surface}"
    textColor: "{colors.dark-text}"
    rounded: "{rounded.control}"
    padding: "1px 10px"
  button-primary-dark:
    backgroundColor: "{colors.dark-accent}"
    textColor: "{colors.dark-canvas}"
    rounded: "{rounded.control}"
    padding: "1px 10px"
  button-hover-dark:
    backgroundColor: "{colors.dark-selected}"
---

# Design System: AI Profile Hub

## Overview

The approved direction is a quiet, compact native workspace in **Operate** mode. System typography, familiar controls and a shared profile list support finding and opening the intended client quickly. English interface copy states that imports are copies and describes launch requests without implying authenticated identity.

This records the implemented PySide6 / Qt Widgets system with the Fusion widget style. Windows, macOS and Linux are targets; visual verification currently covers Windows only. The approved list-and-details composition takes precedence over the evaluated direction seed `seed:c7e30520d8a497ca`.

**Key Characteristics:**

- Compact task-focused pages with persistent navigation.
- System appearance with explicit Light and Dark overrides.
- Flat surfaces, restrained blue emphasis and visible keyboard focus.
- Contextual details and recoverable feedback without routine modal interruption.

## Colors

Blue accents sit against cool neutral surfaces. The frontmatter records both implemented palettes; `profile_switch/qt_support.py` is the runtime source.

### Primary

Accents identify primary actions and focus borders. Primary button text uses the light surface in Light mode and the dark canvas in Dark mode. Selection colors support table selection, ordinary button hover and checked navigation; selected text keeps the normal text color.

### Neutral

Canvas colors cover the workspace and alternate base; surface colors cover the rail, inspector, controls and table. Text colors carry content, muted colors carry secondary labels and placeholders, and border colors delineate surfaces. Buttons use a stronger outline than surrounding panels. Disabled buttons use muted text and a muted outline on the canvas. Feedback includes words rather than relying on color. Status badges add a tone on top of the text: success (green) for an available client or found browser, warning (amber) for checking and the experimental Antigravity CLI, danger (red) for unavailable or failed checks, and neutral (canvas fill) for not yet checked. Each tone uses a tinted background, a matching border and text that meets AA contrast in both palettes. Form errors use the danger text color, and the error banner adds the danger fill and border.

System mode follows Qt's color-scheme hint and responds to changes. The stored override selects the complete Light or Dark palette.

## Typography

Use the platform system font inherited by Qt; no named or bundled family is imposed. Body text is 14 logical pixels, page headings are 22 pixels at weight 600, and section headings are 18 pixels at weight 600. Captions in the inspector are 12 pixels in the muted color. Checked navigation, table headers, badges and primary buttons use weight 600. Other weight, line-height and letter spacing remain platform defaults. These implemented pixel values replace the provisional point-based scale.

## Layout

The initial window is 1220 × 760 logical pixels with a 760 × 560 minimum. A fixed 166-pixel navigation rail sits beside a flexible stacked workspace. The rail uses 16-pixel horizontal margins, a 24-pixel top margin and 20-pixel bottom margin.

Profiles uses 16-pixel top/side margins, a 12-pixel bottom margin and 10-pixel vertical gaps. One header row holds the title and New profile, followed by search and two filters. The main area combines a sortable table and contextual inspector; count, contextual Clear filters and the open action sit below. Launch results occupy a scrollable region capped at 115 pixels.

Rows are 34 pixels high. Initial column widths are 170, 146 and 164 pixels for Profile, Product and Client; the Status column appears only while a profile is running and the last section stretches and columns are resizable. The Client column shows the client name only; the tooltip adds the experimental marker for the Antigravity CLI. The splitter starts at 650/300 with a 280–350-pixel inspector. Inspector content has 16-pixel margins and 8-pixel gaps; actions stay in a fixed footer row.

Below a window width of 1060 pixels, an explicit Details action opens a dedicated page with Back to profiles and Open profile; the inline inspector is hidden. This is a desktop adaptation. Settings and editor margins are 32/28/32/24 pixels; settings use 8-pixel gaps inside a group and 28 pixels between groups, and editor gaps are 16 pixels. Editor fields share one left edge, and Save profile and Cancel follow the last field.

## Elevation & Depth

No custom shadows or decorative motion are implemented. Tonal surfaces, single-pixel borders and the rail separator establish structure. Platform-managed dialogs retain Qt behavior.

## Shapes

Controls, the table and inspector use 6-pixel corners. Badges are fully rounded pills with 9-pixel corners. Borders are one pixel at rest; supported focused controls use a two-pixel accent border.

## Components

### Buttons and navigation

Text-labelled Qt buttons use 1/10-pixel vertical/horizontal padding and a stylesheet minimum height of 28 pixels. Buttons have three roles: primary (accent fill), outlined (default) and flat (no frame until hover or focus); a small link-like role serves inline Copy actions and a nav role the rail. A page has one primary action: on Profiles it is Open profile, or New profile while the list is empty. The inspector footer pairs outlined Sign in and Edit with a More menu: client actions, settings import and transfer, and Remove profile last after a separator. The menu hides actions that do not apply to the kind of profile. Ordinary and checked buttons gain an accent outline on hover. Ordinary buttons also gain the selection fill, and both types use a distinct pressed fill. Primary buttons use accent fill and weight 600, with distinct hover and pressed fills. Keyboard focus uses a two-pixel outline, with a contrasting outline on primary buttons. Disabled buttons keep the same appearance on hover. Rail buttons are left-aligned without a frame; the checked one uses the selection surface and weight 600. Profiles and Settings are the destinations.

### Fields and filters

Search, combo boxes and editor fields share button geometry, the stronger control outline, normal surface and text colors. Combo boxes are sized to their longest entry and draw a text-colored chevron. Search includes Qt's clear affordance. Text field placeholders use the muted color at full opacity. Inputs and combo boxes receive an accent focus border. Editor validation remains in the page and preserves entered values. Check boxes have a 16-pixel box with the control outline and an accent fill when checked. Advanced executable and working-directory fields appear for applicable client types.

### Profile table and inspector

The non-editable table supports sorting, extended row selection and double-click launch. Selected rows add a one-pixel accent line above and below the selection fill, so selection does not rely on the fill alone. While the table has keyboard focus, a 3-pixel accent bar marks the current row, selected or not. Headers use muted text, canvas fill, 8/11-pixel padding and a bottom separator; cells use 4/8-pixel padding without a visible grid. The inspector shows the profile name, the client in muted text, status badges (availability, Running, Experimental for the Antigravity CLI), and compact caption/value rows for session folder, working directory and executable. Long paths are shortened in the middle, keep the full text in a tooltip and have a Copy button; no nested text box or second scroll area is used.

### Empty states and feedback

New profile stays in the page header for empty and populated lists. Clear filters stays next to the result count whenever filters are active. The editor pairs Cancel with its save or import action. Browser settings and profile details show a text badge for detection progress and outcome. Browser settings show the executable name or a recovery hint, with the full path in the tooltip. Operation errors appear in a persistent dismissible banner, editor errors stay in the form, and launch results provide Retry failed when applicable. The status bar supplies supporting feedback. Removal uses a confirmation with No as default; file selection uses Qt dialogs.

### Keyboard and operation state

Use platform New, Find and Refresh shortcuts. Return opens the selection when focus is in the table or search. Controls use text labels or accessible names. Screen titles expose heading semantics, and the navigation destinations expose a single selected choice. Disabled actions track selection and operation state; slow operations run outside the UI thread. Account verification stays in the external client.

## Do's and Don'ts

### Do:

- **Do** use implemented theme roles, inherited system typography and compact spacing.
- **Do** preserve visible focus, readable state words and recoverable feedback.
- **Do** qualify all three native platforms before claiming visual parity.

### Don't:

- **Don't** add marketing headers, dashboard statistics or decorative cards to the approved Profiles workspace.
- **Don't** add slogans, badges that every profile carries or text that repeats a nearby label.
- **Don't** infer successful sign-in or identity from a launch request.
- **Don't** introduce custom fonts, icon systems, shadows or motion absent from the implementation.
