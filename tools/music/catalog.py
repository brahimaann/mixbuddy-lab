import json, glob, re, csv, collections
import numpy as np
import artists
rows = json.load(open('rows.json'))
rel = json.load(open('/mnt/project-files/mixbuddy-lab/music/uniq.json'))
by = {r['path']: r for r in rows}
GN = {'rap': 'Rap', 'rnb': 'R&B', 'afro': 'Afro', 'caribbean': 'Caribbean', 'club': 'Club', 'soul': 'Soul & Funk',
      'latin': 'Latin', 'alt': 'Alt & Other'}
STY = {'street': 'Street', 'trap': 'Trap', 'melodic': 'Melodic', 'lyrical': 'Lyrical & Boom Bap', 'southern': 'Southern Classics',
       'west': 'West Coast & Bay', 'uk': 'UK', 'pop': 'Pop Rap', 'trapsoul': 'Trapsoul', 'neo-soul': 'Neo-Soul',
       'alt-rnb': 'Alt R&B', '90s': '90s', '00s': '00s', '10s': '10s', 'afrobeats': 'Afrobeats', 'amapiano': 'Amapiano',
       'afro-house': 'Afro House', 'afroswing': 'Afroswing', 'alte': 'Alte', 'coupe-decale': 'Coupe-Decale', 'kizomba': 'Kizomba',
       'dancehall': 'Dancehall', 'reggae': 'Reggae', 'soca': 'Soca', 'bouyon': 'Bouyon', 'kompa': 'Kompa',
       'ghetto-tech': 'Ghetto Tech', 'miami-bass': 'Miami Bass', 'jersey': 'Jersey Club', 'footwork': 'Footwork', 'house': 'House',
       'classic': 'Classic', 'boogie': 'Boogie', 'funk': 'Funk', 'gospel': 'Gospel', 'reggaeton': 'Reggaeton', 'funk-br': 'Baile Funk',
       'latin-pop': 'Latin Pop', 'rock': 'Rock', 'indie': 'Indie', 'jazz': 'Jazz', 'jazz-hop': 'Jazz Hop', 'country': 'Country', 'folk': 'Folk'}
# what MixBuddy compares against
TGT = {'rap': 'rap', 'rnb': 'rnb-trapsoul', 'soul': 'rnb-trapsoul', 'afro': 'afro-dancehall', 'caribbean': 'afro-dancehall',
       'club': 'club', 'latin': 'latin', 'alt': 'other'}
recs = []
for i, p in enumerate(rel):
    r = by[p]
    a = re.sub(r' \[\w{22}\]$', '', r['artists'].split(',')[0].strip())
    title = re.sub(r' \[\w{22}\]$', '', r['title'])
    g = artists.TITLE.get(title[:40]) or artists.ART.get(a)
    conf = 'artist'
    if title[:40] in artists.TITLE: conf = 'title'
    if not g:
        g = next(v for k, v in artists.PL.items() if r['playlist'].startswith(k)); conf = 'playlist'
    f = json.load(open(f'feat/{i:04d}.json')); m = f['mix']
    bs = m['band_share_db']
    recs.append(dict(idx=i, path=p, title=title, artists=r['artists'], playlist=r['playlist'], genre=g.split('/')[0],
                     style=g.split('/')[1], how=conf, bpm=f['bpm'], lufs=m['lufs'], crest=m['crest_db'],
                     transient=m['transient_ratio'], sub=bs['sub_bass'], bright=10*np.log10(10**(bs['high_mids']/10)+10**(bs['highs']/10)),
                     width=m['correlation']))
def pct(k):
    v = np.array([x[k] for x in recs]); o = v.argsort().argsort() / (len(v) - 1)
    for x, q in zip(recs, o): x['_' + k] = q
for k in ('transient', 'bright', 'lufs', 'crest', 'sub'): pct(k)
for x in recs:
    # energy: punch + brightness + loudness, minus dynamics; tempo nudges it
    bpm = x['bpm']; fast = 1 if bpm >= 125 else 0
    e = 0.45*x['_transient'] + 0.25*x['_bright'] + 0.15*(1-x['_crest']) + 0.15*fast
    x['energy'] = round(float(e), 3)
    x['dark'] = bool(x['_sub'] > 0.66 and x['_bright'] < 0.4)
QS = {g: np.quantile([x['energy'] for x in recs if x['genre'] == g], [1/3, 2/3]) for g in set(x['genre'] for x in recs)}
for x in recs:
    qs = QS[x['genre']]
    smooth = x['genre'] in ('rnb', 'soul')
    x['vibe'] = 'Hype' if x['energy'] >= qs[1] else ('Groove' if x['energy'] >= qs[0] else ('Smooth' if smooth else 'Chill'))
    if x['dark'] and x['vibe'] != 'Hype': x['vibe2'] = 'Dark'
    x['Genre'] = GN[x['genre']]; x['Style'] = 'Pop' if (x['style'] == 'pop' and x['genre'] != 'rap') else STY[x['style']]; x['target_group'] = 'genre:' + TGT[x['genre']]
json.dump(recs, open('catalog.json', 'w'), indent=0)
print(collections.Counter(x['Genre'] for x in recs))
print(collections.Counter((x['Genre'], x['Style']) for x in recs).most_common(60))
print(collections.Counter(x['vibe'] for x in recs), sum('vibe2' in x for x in recs), collections.Counter(x['how'] for x in recs))
