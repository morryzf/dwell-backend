from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")


def test_primary_settings_actions_share_a_clear_visual_style():
    # 各页的「保存」都挪到了右上角（改了才出现），页面里留下的主按钮是这些。
    primary_buttons = (
        'id="backgroundChoose">从设备选择图片',
    )
    for button in primary_buttons:
        position = INDEX.index(button)
        assert 'class="ap-b go"' in INDEX[position - 80:position]

    primary_rule = INDEX.index(".sheet .ap-b.go {")
    glass_override = INDEX.index("/* Quiet glass edges:")
    assert primary_rule > glass_override
    light_rule = INDEX.index(".sheet .ap-b.go {")
    assert "background: var(--accent) !important;" in INDEX[light_rule:light_rule + 420]
    assert "border-color: var(--accent) !important;" in INDEX[light_rule:light_rule + 420]
    assert "color: #fff !important;" in INDEX[light_rule:light_rule + 420]
    dark_rule = INDEX.index('html[data-theme="dark"] .sheet .ap-b.go {')
    assert "background: #a88699 !important;" in INDEX[dark_rule:dark_rule + 420]
    assert ".sheet .ap-b.go:active { transform: scale(.97); }" in INDEX
    assert "@media (hover: hover) and (pointer: fine)" in INDEX


def test_save_in_the_corner_shows_only_when_something_changed():
    assert "btn.className = 'hbtn hsave'" in INDEX
    assert "btn.hidden = !on;" in INDEX
    for page in ("heartbeat", "api", "mcp", "instructions", "tts"):
        assert "sheetSaveBar('" + page + "'" in INDEX
    for old in ('id="heartbeatSave"', 'id="ttsSaveConnection"', 'id="apSave"', 'id="mcpSave"', 'id="instructionSave"'):
        assert old not in INDEX
