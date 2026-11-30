"""Generate local SVGs from GitHub's public contribution calendar."""
import datetime as dt
import json
import os
from pathlib import Path
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
THEMES = {
    'dark': ('#211D17', '#FCD34D', '#F59E0B', '#D1D5DB', '#514332'),
    'light': ('#FFFBEB', '#786345', '#92400E', '#B45309', '#E6D8BA'),
}

def fetch():
    now = dt.datetime.now(dt.timezone.utc)
    first = now.date() - dt.timedelta(days=29)
    query = '''query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) { contributionsCollection(from:$from,to:$to) {
        contributionCalendar { weeks { contributionDays { date contributionCount } } }
      } }
    }'''
    payload = {'query': query, 'variables': {'login': os.environ['GITHUB_REPOSITORY_OWNER'], 'from': first.isoformat()+'T00:00:00Z', 'to': now.isoformat()}}
    req = urllib.request.Request('https://api.github.com/graphql', data=json.dumps(payload).encode(), headers={'Authorization': 'Bearer '+os.environ['GH_TOKEN'], 'Content-Type':'application/json', 'User-Agent':'profile-activity-graph'})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.load(response)
    if data.get('errors'):
        raise RuntimeError(str(data['errors']))
    weeks = data['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    counts = {day['date']:day['contributionCount'] for week in weeks for day in week['contributionDays']}
    dates = [first + dt.timedelta(days=i) for i in range(30)]
    if any(d.isoformat() not in counts for d in dates):
        raise RuntimeError('Incomplete contribution calendar; retaining previous images.')
    return [(d, counts[d.isoformat()]) for d in dates]

def render(rows, theme):
    bg, text, line, point, grid = THEMES[theme]
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 300" width="1000" height="300" role="img" aria-label="GitHub contribution activity">', f'<rect width="1000" height="300" rx="12" fill="{bg}"/>', f'<g font-family="Verdana,Arial,sans-serif" fill="{text}">', '<text x="500" y="31" text-anchor="middle" font-size="19" font-weight="600">Contribution activity · Last 30 days</text>']
    if not rows:
        svg += ['<text x="500" y="146" text-anchor="middle" font-size="17">Activity graph awaiting its first update.</text>', '<text x="500" y="178" text-anchor="middle" font-size="13">Run the GitHub Actions workflow to load contributions.</text>']
    else:
        maximum = max(4, ((max(n for _, n in rows)+3)//4)*4)
        coords = [(62+i*910/29, 240-n*180/maximum) for i, (_,n) in enumerate(rows)]
        svg += [f'<text x="500" y="49" text-anchor="middle" font-size="11">{sum(n for _,n in rows)} contributions</text>']
        for i in range(5):
            y=240-i*45
            svg += [f'<path d="M62 {y} H972" stroke="{grid}" stroke-width="1" stroke-dasharray="4 5"/>',f'<text x="48" y="{y+4}" text-anchor="end" font-size="12">{maximum*i//4}</text>']
        path=' '.join(f'{x:.2f},{y:.2f}' for x,y in coords)
        svg += [f'<polygon points="62,240 {path} 972,240" fill="{line}" opacity="0.17"/>', f'<polyline points="{path}" fill="none" stroke="{line}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>']
        for (d,n),(x,y) in zip(rows,coords):
            svg += [f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{point}"><title>{d.isoformat()}: {n} contributions</title></circle>']
        for i in (0, 6, 12, 18, 24, 29):
            svg += [f'<text x="{coords[i][0]:.2f}" y="266" text-anchor="middle" font-size="11">{rows[i][0].strftime("%b %d")}</text>']
    svg += ['</g></svg>']
    return '\n'.join(svg)+'\n'

def write(rows):
    images = {theme: render(rows, theme) for theme in THEMES}
    for svg in images.values():
        ET.fromstring(svg)
    for theme, svg in images.items():
        (ROOT/'assets'/f'activity-{theme}.svg').write_text(svg, encoding='utf-8')

if __name__ == '__main__':
    write(fetch())
