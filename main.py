import typer
from pathlib import Path
from jinja2 import Template
import shutil

app = typer.Typer()


@app.command()
def init(name: str, template_path: str):
    target_dir = Path.cwd() / name
    blueprint_dir = Path(template_path)

    if not blueprint_dir.exists():
        typer.echo(
            f"Error: Template directory '{template_path}' does not exist.", err=True
        )
        raise typer.Exit(code=1)

    target_dir.mkdir(parents=True, exist_ok=True)

    for blueprint_file in blueprint_dir.rglob("*"):
        if any(part.startswith(".") for part in blueprint_file.parts):
            continue
        if "node_modules" in blueprint_file.parts:
            continue

        if blueprint_file.is_file():
            relative_path = blueprint_file.relative_to(blueprint_dir)
            new_file_path = target_dir / relative_path
            new_file_path.parent.mkdir(parents=True, exist_ok=True)

            config_extensions = [".json", ".mjs", ".ts", ".js", ".css"]

            if any(relative_path.suffix == ext for ext in config_extensions):
                shutil.copy2(blueprint_file, new_file_path)
                typer.echo(f"Copied static file: {relative_path}")
            else:
                try:
                    with open(blueprint_file, "r", encoding="utf-8") as f:
                        content = f.read()

                    template = Template(content)
                    rendered_content = template.render(project_name=name)

                    with open(new_file_path, "w", encoding="utf-8") as f:
                        f.write(rendered_content)
                    typer.echo(f"Rendered: {relative_path}")

                except Exception as e:
                    typer.echo(f"Rendering failed for {relative_path}, copying raw...")
                    shutil.copy2(blueprint_file, new_file_path)

    typer.echo(f"\nDone! Project '{name}' is ready at: {target_dir}")


if __name__ == "__main__":
    app()
