# {{ project_name }}

> {{ tagline }} — by {{ author }}

You just scaffolded this project with `cast`. This file was a **template**: things
like the title above were written as Jinja placeholders and filled in with the
answers you gave. Open `index.html` in a browser to see the same idea rendered
as a page — no install step, no dependencies.

## What just happened

1. Every file in the `starter` template was copied into this folder. Text files
   passed through Jinja, so `project_name`, `author`, and `tagline` were
   substituted. One exception: `styles.css` was copied **verbatim** — config-like
   extensions (`.json`, `.js`, `.ts`, `.mjs`, `.css`) are never rendered, so
   their curly braces stay safe.
2. The template's `cast.json` manifest was read and then left behind — it
   configures scaffolding but never ships with your project.
3. `git init` ran, so this folder is already a repository.
4. Nothing was installed, because this template's manifest sets
   `"post_init": []` — that's how a template opts out of automatic installs.

## Make your own template

Any folder can be a template:

```
cast add my-template ./some-project      # save a local folder
```

Then drop an `cast.json` in it to add a description, variables, recommended
add-ons, docs links, or custom post-init commands. The `cast.json` in this
template uses most of those features — read it as a working example.
