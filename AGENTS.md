# Desktop GUI conventions

- Read [the GUI design system guide](docs/gui-design-system.md) before changing any desktop interface.
- Build new pages and dialogs with the shared layouts and components in `desktop/ui/`. Reuse or extend a component before adding a new one.
- Use semantic theme tokens and application-wide styles. Keep colors, spacing, type, and repeated selectors out of feature modules.
- Keep reusable presentation independent of API requests, database work, and business rules.
- Preserve existing signals, navigation, validation, workflows, and tests. Cover meaningful changes with targeted tests.
- Label inputs and icon-only actions, expose visible focus, pair semantic colors with text, and verify small-window and high-DPI behavior.
- Document new reusable components and show representative variants in the developer gallery when appropriate.
