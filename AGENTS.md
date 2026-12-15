# Instructions for AI assistants

- Keep the client beginner-friendly: plain HTML, CSS, and JavaScript; use the local Python standard-library server and SQLite for persistence.
- Do not add frameworks or third-party dependencies unless the project owner asks.
- Keep the six MVP features and the Russian-language interface consistent with the README.
- Use semantic HTML, labels for form fields, and basic input validation.
- Escape user-entered text before adding it to HTML. Use `textContent` for plain text.
- Preserve the `frontend/`, `backend/`, and `script/` structure and explain any necessary changes.
- Keep the SQLite database seeded on first startup and preserve stored user data on later starts.
- Keep account roles fixed after registration, enforce their permissions in the API, and reject self-applications.
- Test each changed interaction in a browser when possible.
