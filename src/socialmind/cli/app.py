"""Typer + Rich CLI for SocialMind Agent."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from socialmind.agent.runtime import AgentRuntime
from socialmind.schemas.analysis import ReplyRequest, ReplyStyle
from socialmind.schemas.message import normalize_timestamp

app = typer.Typer(
    name="socialmind",
    help="SocialMind Agent — Local-first, privacy-first personal social AI assistant.",
    no_args_is_help=True,
)
memory_app = typer.Typer(help="Manage traceable contact long-term memories.")
app.add_typer(memory_app, name="memory")

console = Console()


def _runtime() -> AgentRuntime:
    return AgentRuntime()


@app.command("import")
def import_chat(
    file_path: Path = typer.Argument(..., help="Path to JSONL/JSON/CSV/TXT/Markdown chat export"),
    platform: str | None = typer.Option(
        None, "--platform", "-p", help="wechat/telegram/discord/generic"
    ),
    contact: str | None = typer.Option(None, "--contact", "-c", help="Override conversation name"),
    group: bool = typer.Option(False, "--group", help="Mark imported conversation as a group chat"),
    start: str | None = typer.Option(None, "--start", help="Filter messages from ISO timestamp"),
    end: str | None = typer.Option(None, "--end", help="Filter messages up to ISO timestamp"),
) -> None:
    """Import chat records from TXT, Markdown, JSON, JSONL, or CSV with deduplication."""
    rt = _runtime()
    report = rt.importer.import_file(
        file_path,
        platform=platform,
        conversation_id=contact,
        conversation_name=contact,
        is_group=group,
        start_time=start,
        end_time=end,
    )
    table = Table(title="Import Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Source", report.source_path)
    table.add_row("Format", report.file_format)
    table.add_row("Total Records", str(report.total_records))
    table.add_row("Imported (New)", str(report.imported_count))
    table.add_row("Duplicates Skipped", str(report.duplicate_count))
    table.add_row("Filtered Out", str(report.filtered_out_count))
    table.add_row("Errors", str(report.error_count))
    table.add_row("Conversations", ", ".join(report.conversations_affected) or "-")
    console.print(table)
    if report.errors:
        console.print("[yellow]Error samples (first 5):[/yellow]")
        for err in report.errors[:5]:
            console.print(f"  Line {err.line_number}: {err.reason} | {err.raw_snippet}")


@app.command("contacts")
def list_contacts(
    groups_only: bool = typer.Option(False, "--groups-only", help="Show only group chats"),
) -> None:
    """List imported contacts and group chats."""
    rt = _runtime()
    contacts = rt.retriever.list_contacts(is_group=True if groups_only else None)
    table = Table(title="Contacts & Conversations")
    table.add_column("Conversation ID", style="dim")
    table.add_column("Display Name", style="bold cyan")
    table.add_column("Type")
    table.add_column("Platform")
    table.add_column("Messages", justify="right")
    table.add_column("Last Active")
    for c in contacts:
        table.add_row(
            c.conversation_id,
            c.display_name,
            "Group" if c.is_group else "DM",
            c.platform,
            str(c.message_count),
            c.last_message_at.strftime("%Y-%m-%d %H:%M") if c.last_message_at else "-",
        )
    console.print(table)


@app.command("search")
def search_messages(
    contact: str | None = typer.Option(None, "--contact", "-c", help="Contact or group name/ID"),
    query: str | None = typer.Option(None, "--query", "-q", help="Keyword or FTS5 search term"),
    start: str | None = typer.Option(None, "--start", help="Start timestamp"),
    end: str | None = typer.Option(None, "--end", help="End timestamp"),
    limit: int = typer.Option(20, "--limit", "-n", help="Max results"),
) -> None:
    """Search chat messages using SQLite + FTS5."""
    rt = _runtime()
    msgs = rt.retriever.search(
        contact=contact,
        query=query,
        start_time=normalize_timestamp(start) if start else None,
        end_time=normalize_timestamp(end) if end else None,
        limit=limit,
    )
    if not msgs:
        console.print("[yellow]No matching messages found.[/yellow]")
        return
    table = Table(title=f"Search Results ({len(msgs)})")
    table.add_column("ID", style="dim", max_width=16)
    table.add_column("Time", style="cyan")
    table.add_column("Sender", style="green")
    table.add_column("Content")
    for m in msgs:
        table.add_row(
            m.message_id,
            m.timestamp.strftime("%Y-%m-%d %H:%M"),
            m.sender_name,
            m.content,
        )
    console.print(table)


@app.command("stats")
def show_stats(
    contact: str = typer.Option(..., "--contact", "-c", help="Contact or group name/ID"),
) -> None:
    """Show objective interaction statistics for a conversation."""
    rt = _runtime()
    stats = rt.retriever.get_statistics(contact=contact)
    if not stats:
        console.print(f"[red]Contact not found: {contact}[/red]")
        raise typer.Exit(code=1)
    body = (
        f"总消息数：{stats.total_messages}\n"
        f"各方消息数：{stats.messages_by_sender}\n"
        f"平均消息字数：{stats.avg_length_by_sender}\n"
        f"主动开启会话次数：{stats.initiated_sessions_by_sender}\n"
        f"回复延迟中位数（秒）：{stats.median_reply_seconds_by_sender}\n"
        f"高频关键词：{', '.join(stats.top_keywords) or '无'}\n"
        "说明：以上指标均为客观统计，不等同于对方的好感程度或心理状态。"
    )
    console.print(
        Panel(body, title=f"Interaction Statistics — {stats.display_name}", border_style="blue")
    )


@app.command("analyze")
def analyze_chat(
    contact: str = typer.Option(..., "--contact", "-c", help="Contact name or ID"),
    days: int = typer.Option(30, "--days", "-d", help="Lookback window in days"),
    question: str = typer.Option(
        "总结我们最近的聊天内容、互动变化与可改进的沟通习惯。",
        "--question",
        "-q",
        help="Natural language analysis question",
    ),
) -> None:
    """Analyze a conversation with strict separation of facts, observations, inferences, and suggestions."""
    rt = _runtime()
    result = rt.analysis_engine.analyze_conversation(contact=contact, question=question, days=days)
    sections = [
        "[bold green]1. 客观事实（Facts）[/bold green]\n"
        + ("\n".join(f"- {x}" for x in result.facts) or "- 无"),
        "[bold cyan]2. 基于数据的观察（Observations）[/bold cyan]\n"
        + ("\n".join(f"- {x}" for x in result.observations) or "- 无"),
        "[bold yellow]3. 存在不确定性的推测（Uncertain Inferences）[/bold yellow]\n"
        + ("\n".join(f"- {x}" for x in result.uncertain_inferences) or "- 无"),
        "[bold magenta]4. 可执行沟通建议（Suggestions）[/bold magenta]\n"
        + ("\n".join(f"- {x}" for x in result.suggestions) or "- 无"),
    ]
    if result.citations:
        cite_lines = [
            f"- [{c.timestamp}] {c.sender_name}: {c.excerpt} (ID: {c.message_id})"
            for c in result.citations
        ]
        sections.append("[bold]5. 引用依据（Citations）[/bold]\n" + "\n".join(cite_lines))
    sections.append(f"[dim]{result.disclaimer}[/dim]")
    console.print(
        Panel("\n\n".join(sections), title=f"Chat Analysis — {contact}", border_style="green")
    )


@app.command("reply")
def generate_reply(
    contact: str = typer.Option(..., "--contact", "-c", help="Contact name or ID"),
    message: str = typer.Option(..., "--message", "-m", help="Latest incoming message"),
    intent: str = typer.Option("自然回应并推进对话", "--intent", "-i", help="Your intent"),
    style: str = typer.Option(
        "自然",
        "--style",
        "-s",
        help="表达风格：自然/幽默/简洁/真诚/正式/轻松/高情商",
    ),
) -> None:
    """Generate natural reply suggestions (human-in-the-loop, never auto-sent)."""
    valid_styles: tuple[ReplyStyle, ...] = (
        "自然",
        "幽默",
        "简洁",
        "真诚",
        "正式",
        "轻松",
        "高情商",
    )
    if style not in valid_styles:
        console.print(
            f"[red]Unsupported style '{style}'. Choose from: {', '.join(valid_styles)}[/red]"
        )
        raise typer.Exit(code=1)
    rt = _runtime()
    res = rt.analysis_engine.generate_reply(
        ReplyRequest(
            contact=contact,
            latest_message=message,
            intent=intent,
            style=style,  # type: ignore[arg-type]
        )
    )
    alts = "\n".join(f"- {a}" for a in res.alternatives) or "- 无"
    issues = "\n".join(f"- {p}" for p in res.potential_issues) or "- 无"
    body = (
        f"[bold green]推荐回复（{res.style}）：[/bold green]\n{res.recommended_reply}\n\n"
        f"[bold cyan]备选回复：[/bold cyan]\n{alts}\n\n"
        f"[bold]回复思路：[/bold]\n{res.reasoning}\n\n"
        f"[bold yellow]可能存在的沟通问题：[/bold yellow]\n{issues}\n\n"
        f"[dim]{res.manual_send_notice}[/dim]"
    )
    console.print(Panel(body, title=f"Reply Assistant — {contact}", border_style="cyan"))


@memory_app.command("show")
def memory_show(
    contact: str = typer.Option(..., "--contact", "-c", help="Contact name or ID"),
) -> None:
    """Display traceable long-term memories for a contact."""
    rt = _runtime()
    items = rt.memory_manager.get_contact_memories(contact)
    if not items:
        console.print(f"[yellow]No long-term memories stored for '{contact}'.[/yellow]")
        return
    table = Table(title=f"Contact Memory — {contact}")
    table.add_column("ID", style="dim")
    table.add_column("Category", style="cyan")
    table.add_column("Type")
    table.add_column("Conf", justify="right")
    table.add_column("Content")
    table.add_column("Sources", style="dim")
    for item in items:
        table.add_row(
            item.memory_id,
            item.category,
            item.fact_type,
            f"{item.confidence:.2f}",
            item.content,
            ", ".join(item.source_message_ids) or "manual",
        )
    console.print(table)


@memory_app.command("add")
def memory_add(
    contact: str = typer.Option(..., "--contact", "-c", help="Contact name or ID"),
    category: str = typer.Option("shared_topic", "--category", help="Memory category"),
    content: str = typer.Option(..., "--content", help="Memory content"),
    source: str | None = typer.Option(None, "--source", help="Source message_id"),
    fact_type: str = typer.Option("fact", "--fact-type", help="fact or inference"),
    confidence: float = typer.Option(0.9, "--confidence", help="Confidence 0.0-1.0"),
) -> None:
    """Add or update a contact memory item and refresh its Markdown view."""
    rt = _runtime()
    saved = rt.memory_manager.add_or_update_memory(
        contact=contact,
        category=category,  # type: ignore[arg-type]
        content=content,
        source_message_ids=[source] if source else [],
        confidence=confidence,
        fact_type=fact_type,  # type: ignore[arg-type]
    )
    console.print(f"[green]Saved memory {saved.memory_id} for {saved.conversation_id}.[/green]")


@app.command("summarize")
def summarize_group(
    group: str = typer.Option(..., "--group", "-g", help="Group chat name or ID"),
    limit: int = typer.Option(100, "--limit", "-n", help="Max recent group messages"),
) -> None:
    """Summarize a group chat (daily summary, tech updates, notices, todos, links)."""
    rt = _runtime()
    res = rt.analysis_engine.summarize_group(group=group, limit=limit)
    body = (
        f"[bold green]群聊摘要（共 {res.message_count} 条）：[/bold green]\n{res.daily_summary}\n\n"
        f"[bold cyan]技术资讯：[/bold cyan]\n"
        + ("\n".join(f"- {x}" for x in res.tech_updates) or "- 无")
        + "\n\n"
        "[bold yellow]重要通知：[/bold yellow]\n"
        + ("\n".join(f"- {x}" for x in res.important_notices) or "- 无")
        + "\n\n"
        "[bold magenta]待办事项：[/bold magenta]\n"
        + ("\n".join(f"- {x}" for x in res.todos) or "- 无")
        + "\n\n"
        "[bold]有价值链接：[/bold]\n" + ("\n".join(f"- {x}" for x in res.useful_links) or "- 无")
    )
    console.print(Panel(body, title=f"Group Summary — {res.group_name}", border_style="magenta"))


@app.command("delete-contact")
def delete_contact(
    contact: str = typer.Option(..., "--contact", "-c", help="Contact name or ID"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Confirm permanent deletion"),
) -> None:
    """Delete a contact and cascade-remove all messages, FTS5 index entries, and memories."""
    if not yes:
        confirmed = typer.confirm(
            f"Permanently delete all local data and memories for '{contact}'?"
        )
        if not confirmed:
            console.print("Cancelled.")
            return
    rt = _runtime()
    res = rt.delete_contact(contact)
    if res.get("deleted"):
        console.print(
            f"[green]Deleted {res['conversation_id']} "
            f"(messages={res['deleted_messages']}, memories={res['deleted_memories']}).[/green]"
        )
    else:
        console.print(f"[yellow]Contact not found: {contact}[/yellow]")


@app.command("chat")
def interactive_chat() -> None:
    """Start an interactive multi-turn SocialMind Agent session."""
    rt = _runtime()
    console.print(
        Panel(
            "欢迎使用 SocialMind 交互式助手（输入 exit / quit 退出）。\n"
            "示例：'帮我总结一下最近和 Alice 的聊天。' -> '那我接下来应该怎么回复？'",
            title="SocialMind Interactive Agent",
            border_style="green",
        )
    )
    active_contact: str | None = None
    while True:
        try:
            user_input = console.input("[bold cyan]User>[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\nBye.")
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "q"}:
            console.print("Bye.")
            break
        state = rt.chat(user_input, active_contact=active_contact)
        if state.active_contact:
            active_contact = state.active_contact
        console.print(
            Panel(state.final_answer, title=f"Agent ({state.status})", border_style="blue")
        )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
