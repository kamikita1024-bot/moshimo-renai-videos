#!/usr/bin/env python3
"""書き出した動画を投稿ストックに追加する。
使い方: python3 studio/engine/add_post.py <番号> <題> <キャプションのテキストファイル>
(リポジトリのいちばん上で実行。videos/<番号>.mp4 が先に置いてあること)"""
import json, sys, os
no, title, capfile = sys.argv[1], sys.argv[2], sys.argv[3]
cap = open(capfile, encoding='utf-8').read().strip()
assert len(cap) < 2200, 'キャプションが長すぎます'
assert '※AI生成のフィクション' in cap, 'AI生成のフィクション表記がありません'
assert os.path.getsize(f'videos/{no}.mp4') > 100000, '動画がありません'
posts = json.load(open('posts.json', encoding='utf-8'))
assert all(p['no'] != no for p in posts), 'その番号はもうあります'
posts.append({'no': no, 'title': title, 'video': f'videos/{no}.mp4', 'url': f'https://raw.githubusercontent.com/kamikita1024-bot/moshimo-renai-videos/main/videos/{no}.mp4', 'caption': cap})
posts.sort(key=lambda p: int(p['no']))
json.dump(posts, open('posts.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('追加しました', no, title, '／ストック合計', len(posts))
