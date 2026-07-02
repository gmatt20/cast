# ol — outline

Spin up projects in seconds. Save your own repos (local or from GitHub) as templates, scaffold new projects from them, layer on add-ons like Tailwind, Supabase, or Prisma, and land straight in your editor.

## Install

```sh
coming soon!
```

## Usage

Run `ol` with no arguments for the interactive menu:

```sh
ol
```

Or use it directly:

```sh
ol init myapp nextjs      # scaffold 'myapp' from the 'nextjs' template
ol add nextjs ~/code/my-starter   # save a local directory as a template
ol list                   # list saved templates
ol remove nextjs          # delete a template
```

Templates live in `~/.project_templates`. When scaffolding, files are rendered with Jinja2 (`{{ project_name }}` is available), `git init` runs automatically, and dependency installs (`npm install`, `pip install`, `cargo build`, …) are detected and run for you.
