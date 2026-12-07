import unittest
from pathlib import Path

HTML = (Path(__file__).parents[1] / "static" / "index.html").read_text(encoding="utf-8")


class AvatarsWebStaticTest(unittest.TestCase):
    def test_avatars_are_loaded_from_the_server(self):
        self.assertIn("fetch('api/avatars', { cache: 'no-store' })", HTML)
        self.assertIn("loadAvatars();", HTML)

    def test_avatars_are_saved_with_put(self):
        self.assertIn("fetch('api/avatars/' + encodeURIComponent(who)", HTML)
        self.assertIn("method: 'PUT'", HTML)

    def test_avatar_with_image_opens_menu_first(self):
        self.assertIn("if (avatarCache[who]) openAvatarMenu(btn, who);", HTML)
        self.assertIn("else pickAvatar(who);", HTML)
        self.assertIn("menu.className = 'msg-more avatar-menu on';", HTML)
        for label in ("item('换一张'", "item('移除头像'", "item('取消'"):
            self.assertIn(label, HTML)
        self.assertIn("await saveAvatar(who, '');", HTML)  # 移除直接清空，不进裁剪
        self.assertNotIn('class="ac-remove"', HTML)

    def test_show_avatars_toggle_is_stored_locally(self):
        self.assertIn("const AVATAR_SHOW_KEY = 'dwellShowAvatars'", HTML)
        self.assertIn("memorySwitchRow('显示头像'", HTML)
        self.assertIn("html.no-avatars .avatar-line { display: none; }", HTML)

    def test_crop_modal_renders_a_256_jpeg(self):
        self.assertIn("canvas.width = 256; canvas.height = 256;", HTML)
        self.assertIn("canvas.toDataURL('image/jpeg', 0.85)", HTML)
        for label in ("取消", "用这张"):
            self.assertIn(label, HTML)

    def test_avatar_goes_on_the_first_row_of_each_run(self):
        self.assertIn("function paintAvatars()", HTML)
        self.assertIn("const start = spk !== prevSpk", HTML)
        self.assertIn("width: 46px; height: 46px; border-radius: 50%;", HTML)


if __name__ == "__main__":
    unittest.main()
