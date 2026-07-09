# starter

You just scaffolded this project with `cast`. Open `index.html` in a browser —
no install step, no dependencies.

## What just happened

1. Every file in the `starter` template was copied into this folder,
   byte-for-byte. A template is a real, working project — what you save is
   exactly what you get back.
2. The template's `cast.json` manifest was read and then left behind — it
   configures scaffolding but never ships with your project.
3. `git init` ran, so this folder is already a repository.
4. Nothing was installed, because this template's manifest sets
   `"post_init": []` — that's how a template opts out of automatic installs.
   Templates with a `package.json`, `requirements.txt`, `go.mod`, and so on
   get their dependencies installed automatically, using the same package
   manager the template was built with (pnpm, uv, bun, ...).

## Make your own template

Any folder can be a template:

```
cast add my-template ./some-project      # save a local folder
```

Then drop a `cast.json` in it to add a description, recommended add-ons, docs
links, or custom post-init commands. The `cast.json` in this template is a
working example.
