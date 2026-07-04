import questionary

# One prompt style for the whole app so questionary matches the rich blue/cyan
# output. ansi* colors follow the user's terminal theme instead of fixed hex.
Q_STYLE = questionary.Style(
    [
        ("qmark", "fg:ansiblue bold"),
        ("question", "bold"),
        ("answer", "fg:ansicyan bold"),
        ("pointer", "fg:ansiblue bold"),
        ("highlighted", "fg:ansicyan bold"),
        ("selected", "fg:ansicyan"),
        ("instruction", "fg:ansibrightblack"),
        ("separator", "fg:ansibrightblack"),
    ]
)
