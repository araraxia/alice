# Window System Checklist

## Notes
- `√` / `Alt+251`
- `×` / `Alt+0215`

## Template

Here is a template checklist that each window needs to follow:

```text
| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | | | |
| Clicking open again (double-click or tap twice) | | | how many copies? |
| Drag by the title bar | | | |
| Clicking inside brings it to the front | | | |
| Title bar shows active/inactive colour | | | |
| Close with X | | | |
| Close with Escape | | | |
| Taskbar: button appears / minimise / restore / removed on close | | | |
| Reopens after closing | | | |
| Size looks right / fits on screen | | | width × height |
| Open location | | | |
```

## Existing Content

| Window | Opened by | Created by today | Added to checklist |
| --- | --- | --- | --- |
| [Index](#index) | Start button on the taskbar (already on screen at load) | static HTML | √ |
| [Background controls](#background-controls) | "BG" button in the index | static HTML (data-taskbar-deferred) | |
| [Theme Preview](#theme-preview) / [Manager](#theme-manager) / [Gallery](#theme-gallery) | buttons in the index | WindowInitializer | |
| [Login](#login) / [Register](#register) | buttons in the index | WindowInitializer | |
| [Login success](#login-success-popup) / [error](#login-error-popup) popup | submitting the login form | built by hand in login.js | |
| [Showcase](#showcase) / [Blog](#blog) | buttons in the index | WindowInitializer | |
| [Blog editor](#blog-editor) | inside Blog | OpenWindow + manual registration | |
| [Minecraft](#minecraft) | desktop icon | WindowInitializer + openOrFocus | |
| [Minecraft Register](#minecraft-register) | button inside Minecraft | WindowInitializer + openOrFocus | |
| [OSRS Tools](#osrs-tools) | desktop icon | osrsIndex (its own code) | |
| [Super Combats](#super-combats) / [Goading Regens](#goading-regens) / [Item Search](#item-search) / [Herblore](#herblore) | buttons inside OSRS Tools | WindowInitializer.assignOpenButton | |
| [Price graph](#price-graph) | an item in Item Search or Herblore | OpenWindow(html) + manual registration | |
| [Theme colour editor](#theme-colour-editor) | inside Theme Manager | built by hand in theme_manager.js | |
| [Cat loader](#cat-loader) | shown while windows load | cat_loader.js | |

### Index

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Visible and centred on page load | √ | √ | |
| Start button while Index is in front → hides it | √ | √ | |
| Start button while hidden → shows it again | √ | √ | |
| Start button while behind another window → brings it to the front | √ | √ | |
| Start button shows the pressed/active state correctly | √ | √ | |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Escape while Index is in front | ? | - | BUG: Closes last active window that isn't index, rather than the current active window. It shouldn't close the index window, but it shouldn't allow closing other windows with escape while focused. |
| Not listed as a separate taskbar button | √ | √ | the Start button stands in for it |
| Size looks right / fits on screen | √ | √ | width × height |

### Background controls

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | how many copies? |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | × | - | |
| Taskbar: button appears / minimise / restore / removed on close | × | × | Closes when clicking the focused taskbar button rather tha minimising. Restoring focus works as intended. |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | × | width × height |
| Open Location | Top Right | Top Right | |

### Theme Preview

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. The second window opened does disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Theme Manager

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. The second window opened does disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Theme Gallery

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. The second window opened does disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Login

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Register

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Login success popupo

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Login error popup

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Showcase

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Blog

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Blog editor

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | √ | √ | Opens one new window per click, not intended. Doesn't disable the button. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | Only if the windows weren't duplicated |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Close with Escape | √ | - | Duplicated windows do not get closed (duplicated windows are not inteded) |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | × | × | Large gap between the title bar and the top of the window, leaving blank space. |
| Open location | Center | Center | |

### Minecraft

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again just refocuses the window (This is the intended function) |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Minecraft Register

> This is the ideal functionality of the window with how the buttons function. There should be a boolean argument for if the button disables, and when the button is not disabled it should refocus the open window when clicked rather than create a new one (unless the allow duplicate window function is enabled).

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again just refocuses the window (This is the intended function, and how I'd like any not-disabled buttons to function when clicked again.) |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### OSRS Tools

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again does nothing. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | width × height |
| Open location | Center | Center | |

### Super Combats

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again does nothing. |
| Drag by the title bar | √ | × | |
| Disables the source button | × | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | Struggles slightly on smaller screens. |
| Open location | Center | Center | |

### Goading Regens

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again does nothing. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | Struggles slightly on smaller screens. |
| Open location | Center | Center | |

### Item Search

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again does nothing. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | |
| Open location | Center | Center | |

### Herblore

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again does nothing. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | Struggles slightly on smaller screens, sets position then has to recalculate position after populating data (which should be fine, but is kind of buggy) |
| Open location | Center | Center | |

### Price graph

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again does nothing. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | |
| Open location | Center | Center | |

### Theme colour editor

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens from its button/icon | √ | √ | |
| Clicking open again (double-click or tap twice) | × | × | Clicking the button again refocuses the color editor. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | √ | √ | |
| Close with Escape | √ | - | |
| Taskbar: button appears / minimise / restore / removed on close | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | × | × | Window is too small for it's content. |
| Open location | Center | Center | |

### Cat loader

| Check | Desktop | Phone | Notes |
| --- | --- | --- | --- |
| Opens when triggered | √ | √ | |
| Triggering opens again | ? | ? | It kills the existing window and spawns a new one, but never duplicates. |
| Drag by the title bar | √ | × | |
| Clicking inside brings it to the front | √ | √ | |
| Title bar shows active/inactive colour | √ | √ | |
| Close with X | - | - | |
| Close with Escape | × | - | Intended, the loader shouldn't be manually closable |
| Taskbar: does not appear | √ | √ | |
| Reopens after closing | √ | √ | |
| Size looks right / fits on screen | √ | √ | |
| Open location | Center | Center | |
