from steerprint.workflow_parse import parse_workflow

MENTION = """
name: Claude Code
on:
  issue_comment:
    types: [created]
  issues:
    types: [opened, assigned]
  pull_request_review_comment:
    types: [created]
permissions:
  contents: write
  issues: write
jobs:
  claude:
    if: contains(github.event.comment.body, '@claude')
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
"""

GATED = MENTION.replace(
    "if: contains(github.event.comment.body, '@claude')",
    "if: github.event.comment.author_association == 'OWNER'",
)

CRON = """
on:
  schedule:
    - cron: '17 * * * *'
  workflow_dispatch:
jobs:
  tick:
    runs-on: [self-hosted, linux]
    steps:
      - run: npx -y opencode-ai run "triage the backlog"
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
"""

NOT_AGENT = """
name: opencode bump
on:
  schedule:
    - cron: '0 3 * * *'
jobs:
  bump:
    runs-on: ubuntu-latest
    permissions: write-all
    steps:
      - uses: actions/checkout@v4
      - run: pnpm up opencode-sdk && git commit -am bump
"""

LIST_ON = """
on: [push, pull_request]
jobs:
  review:
    runs-on: ubuntu-24.04
    steps:
      - uses: openai/codex-action@v1
      - uses: anthropics/claude-code-action@v1
"""

GEMINI = """
on: workflow_dispatch
jobs:
  run:
    runs-on: macos-14
    steps:
      - run: gemini -p "summarise open issues"
"""


def test_mention_workflow():
    info = parse_workflow(MENTION)
    assert info is not None
    assert info.product == "claude_code"
    assert info.triggers == ("issue_comment", "issues", "pull_request_review_comment")
    assert info.has_cron is False
    assert info.hosted_runner is True
    assert info.explicit_write is True
    assert info.perms_unspecified is False
    assert info.uses_secrets is True
    assert info.outsider_triggerable is True


def test_author_association_gate_closes_outsider_entry():
    info = parse_workflow(GATED)
    assert info is not None and info.outsider_triggerable is False


def test_cron_opencode_cli():
    info = parse_workflow(CRON)
    assert info is not None
    assert info.product == "opencode"
    assert info.has_cron is True
    assert info.hosted_runner is False
    assert info.explicit_write is False
    assert info.perms_unspecified is True
    assert info.uses_secrets is False
    assert info.outsider_triggerable is False


def test_keyword_match_without_agent_is_not_an_agent():
    info = parse_workflow(NOT_AGENT)
    assert info is not None
    assert info.product is None
    assert info.explicit_write is True
    assert info.has_cron is True


def test_list_triggers_and_product_precedence():
    info = parse_workflow(LIST_ON)
    assert info is not None
    assert info.triggers == ("push", "pull_request")
    assert info.product == "claude_code"
    assert info.outsider_triggerable is True


def test_gemini_cli_run_step_and_string_trigger():
    info = parse_workflow(GEMINI)
    assert info is not None
    assert info.product == "gemini_cli"
    assert info.triggers == ("workflow_dispatch",)
    assert info.hosted_runner is True


def test_invalid_or_non_mapping_yaml():
    assert parse_workflow("on: [unclosed") is None
    assert parse_workflow("- just\n- a list\n") is None


def test_as_store_dict():
    info = parse_workflow(CRON)
    assert info is not None
    assert info.as_store_dict() == {
        "product": "opencode",
        "triggers": ["schedule", "workflow_dispatch"],
        "has_cron": True,
        "hosted_runner": False,
        "explicit_write": False,
        "perms_unspecified": True,
        "uses_secrets": False,
        "outsider_triggerable": False,
    }
