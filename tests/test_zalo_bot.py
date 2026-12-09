import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from zalo_bot import telegram
from zalo_bot.zalo import ZaloBot, ZaloError, split_text, parse_update
from zalo_bot.bot import TinBot, State, format_post

FIX = os.path.join(os.path.dirname(__file__), 'fixtures', 'tg_channel.html')
HTML = open(FIX, encoding='utf-8').read()


class Parse(unittest.TestCase):
    def setUp(self):
        self.posts = telegram.parse_channel_html(HTML)

    def test_posts_in_order(self):
        self.assertEqual([p['id'] for p in self.posts], [101, 102, 103])
        self.assertEqual(self.posts[0]['url'], 'https://t.me/tinck/101')
        self.assertEqual(self.posts[0]['channel'], 'tinck')

    def test_text_with_br_and_entities(self):
        self.assertEqual(self.posts[0]['text'], 'VN-Index tăng 12 điểm\nKhối ngoại mua ròng & chi tiết')
        self.assertEqual(self.posts[0]['date'], '2026-12-09T08:00:00+00:00')

    def test_reply_quote_skipped_and_photo(self):
        p = self.posts[1]
        self.assertEqual(p['text'], 'FPT công bố lợi nhuận quý 4\n\nTăng 20% so với cùng kỳ')
        self.assertEqual(p['photo'], 'https://cdn4.telesco.pe/file/abc.jpg')

    def test_photo_only(self):
        self.assertEqual(self.posts[2]['text'], '')
        self.assertEqual(self.posts[2]['photo'], 'https://cdn4.telesco.pe/file/def.jpg')

    def test_normalize(self):
        for s in ['@tinck', 'tinck', 'https://t.me/tinck', 't.me/s/tinck', 'https://t.me/tinck/102?x=1']:
            self.assertEqual(telegram.normalize_channel(s), 'tinck', s)
        self.assertEqual(telegram.normalize_channel('a b'), '')

    def test_fetch_uses_s_url(self):
        seen = []
        posts = telegram.fetch_channel('@tinck', opener=lambda u: seen.append(u) or HTML)
        self.assertEqual(seen, ['https://t.me/s/tinck'])
        self.assertEqual(len(posts), 3)


class FakePost:
    def __init__(self, replies=None):
        self.calls = []
        self.replies = replies or {}

    def __call__(self, url, payload, timeout):
        method = url.rsplit('/', 1)[1]
        self.calls.append((url, method, payload))
        r = self.replies.get(method, {'ok': True, 'result': {}})
        return r.pop(0) if isinstance(r, list) else r

    def sent(self, method='sendMessage'):
        return [p for _, m, p in self.calls if m == method]


class Zalo(unittest.TestCase):
    def test_url_and_payload(self):
        fp = FakePost()
        ZaloBot('123:abc', post=fp).send_message('u1', 'xin chào')
        self.assertEqual(fp.calls[0][0], 'https://bot-api.zapps.me/bot123:abc/sendMessage')
        self.assertEqual(fp.calls[0][2], {'chat_id': 'u1', 'text': 'xin chào'})

    def test_error_raises(self):
        fp = FakePost({'getMe': {'ok': False, 'error_code': 401, 'description': 'Unauthorized'}})
        with self.assertRaises(ZaloError):
            ZaloBot('t', post=fp).get_me()

    def test_get_updates_shapes(self):
        u = {'message': {'text': 'hi', 'chat': {'id': 'c'}}}
        fp = FakePost({'getUpdates': [{'ok': True, 'result': u}, {'ok': True, 'result': [u, u]},
                                      {'ok': False, 'error_code': 408, 'description': 'timeout'}]})
        z = ZaloBot('t', post=fp)
        self.assertEqual(len(z.get_updates()), 1)
        self.assertEqual(len(z.get_updates()), 2)
        self.assertEqual(z.get_updates(), [])

    def test_split(self):
        text = ('a' * 900 + '\n') * 5
        parts = split_text(text, 2000)
        self.assertTrue(all(len(p) <= 2000 for p in parts))
        self.assertEqual(''.join(parts).replace('\n', ''), 'a' * 4500)
        self.assertEqual(split_text('x' * 4500, 2000), ['x' * 2000, 'x' * 2000, 'x' * 500])

    def test_parse_update(self):
        m = parse_update({'message': {'from': {'id': 'u9', 'display_name': 'An'}, 'chat': {'id': 'c9'}, 'text': ' /tin '}})
        self.assertEqual(m, {'chat_id': 'c9', 'user_id': 'u9', 'name': 'An', 'text': '/tin'})
        self.assertIsNone(parse_update({}))


def make_bot(posts_by_call, **kw):
    fp = FakePost()
    st = State(os.path.join(tempfile.mkdtemp(), 's.json'))
    calls = iter(posts_by_call)
    bot = TinBot(ZaloBot('t', post=fp), st, fetch=lambda ch: next(calls), **kw)
    return bot, fp, st


class Forwarding(unittest.TestCase):
    def setUp(self):
        self.all = telegram.parse_channel_html(HTML)

    def test_first_run_marks_only(self):
        bot, fp, st = make_bot([self.all[:2], self.all])
        st.channels['tinck'] = None
        st.subscribers.append('c1')
        self.assertEqual(bot.check_channels(), 0)
        self.assertEqual(st.channels['tinck'], 102)
        self.assertEqual(fp.sent(), [])
        self.assertEqual(bot.check_channels(), 1)
        self.assertEqual(st.channels['tinck'], 103)
        self.assertIn('https://t.me/tinck/103', fp.sent()[0]['text'])
        # trạng thái được lưu ra file
        self.assertEqual(State(st.path).channels['tinck'], 103)

    def test_keywords_and_fixed_chats(self):
        bot, fp, st = make_bot([self.all], keywords=['fpt'], fixed_chats=['g1'])
        st.channels['tinck'] = 100
        st.subscribers.append('g1')
        self.assertEqual(bot.check_channels(), 1)
        self.assertEqual([p['chat_id'] for p in fp.sent()], ['g1'])
        self.assertIn('FPT', fp.sent()[0]['text'])

    def test_fetch_error_does_not_crash(self):
        bot, fp, st = make_bot([])
        bot.fetch = lambda ch: (_ for _ in ()).throw(OSError('mạng'))
        st.channels['tinck'] = 1
        self.assertEqual(bot.check_channels(), 0)
        self.assertEqual(st.channels['tinck'], 1)


def msg(text, chat='c1', user='u1'):
    return {'chat_id': chat, 'user_id': user, 'name': '', 'text': text}


class Commands(unittest.TestCase):
    def test_subscribe_cycle(self):
        bot, fp, st = make_bot([])
        self.assertIn('Đã đăng ký', bot.handle(msg('/dangky')))
        self.assertIn('rồi', bot.handle(msg('/dangky')))
        self.assertEqual(st.subscribers, ['c1'])
        self.assertIn('huỷ', bot.handle(msg('/huy')))
        self.assertEqual(st.subscribers, [])

    def test_admin_channels(self):
        bot, fp, st = make_bot([], admins=['boss'])
        self.assertIn('quản trị', bot.handle(msg('/themkenh tinck')))
        self.assertIn('Đã thêm', bot.handle(msg('/themkenh https://t.me/tinck', user='boss')))
        self.assertIn('tinck', st.channels)
        self.assertIn('t.me/tinck', bot.handle(msg('/kenh')))
        self.assertIn('Đã bỏ', bot.handle(msg('/xoakenh @tinck', user='boss')))
        self.assertNotIn('tinck', st.channels)

    def test_tin_latest_first(self):
        bot, fp, st = make_bot([self.posts()])
        st.channels['tinck'] = 103
        out = bot.handle(msg('/tin 2'))
        self.assertLess(out.index('tinck/103'), out.index('tinck/102'))
        self.assertNotIn('tinck/101', out)

    def posts(self):
        return telegram.parse_channel_html(HTML)

    def test_non_command_ignored_and_reply_sent(self):
        bot, fp, st = make_bot([])
        self.assertIsNone(bot.handle(msg('chào')))
        bot.on_update({'message': {'chat': {'id': 'c5'}, 'from': {'id': 'u5'}, 'text': '/id'}})
        self.assertIn('c5', fp.sent()[0]['text'])

    def test_format_truncates(self):
        p = {'channel': 'x', 'text': 'từ ' * 1000, 'url': 'https://t.me/x/1'}
        self.assertLess(len(format_post(p)), 1700)


if __name__ == '__main__':
    unittest.main()
