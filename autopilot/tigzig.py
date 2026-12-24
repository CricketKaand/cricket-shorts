"""TigZig ball-by-ball database (Cricsheet data, ODC-BY; free, no key) as a third candidate source for the
fact-finder (owner said yes 24 Dec 2026).

It finds India men's T20I innings and spells that the Wikipedia "centuries / five-wicket hauls" lists never
contain: 75+ run blitzes and 4-wicket spells. Each candidate still has to match the Wikipedia tour page
(factfinder.verify) before it becomes a fact, so every number is on two independent sources.
Source 1 link = the match's Cricinfo page (Cricsheet match ids are Cricinfo ids).
"""
import datetime as dt, json, urllib.request
from .util import log

API = "https://db-mcp.tigzig.com/v1/query/duckdb"
SINCE = "2016-01-01"
KNOWN = ["Abhishek Sharma", "Tilak Varma", "Sanju Samson", "Ruturaj Gaikwad", "Hardik Pandya", "Arshdeep Singh",
         "Varun Chakravarthy", "Rinku Singh", "Ishan Kishan", "Shivam Dube", "Yashasvi Jaiswal", "Washington Sundar",
         "Ravi Bishnoi", "Axar Patel", "Suryakumar Yadav", "Rohit Sharma", "Virat Kohli", "KL Rahul", "Shubman Gill",
         "Rishabh Pant", "Jasprit Bumrah", "Kuldeep Yadav", "Yuzvendra Chahal", "Bhuvneshwar Kumar", "Deepak Chahar",
         "Ravindra Jadeja", "Mohammed Siraj", "Mohammed Shami", "Shreyas Iyer", "Dinesh Karthik", "Harshal Patel",
         "Shikhar Dhawan", "MS Dhoni", "Ravichandran Ashwin", "Umran Malik", "Mukesh Kumar", "Avesh Khan",
         "Nitish Kumar Reddy", "Harshit Rana", "Prasidh Krishna", "Venkatesh Iyer", "Deepak Hooda"]
WICKET_TYPES = "('bowled','caught','lbw','stumped','caught and bowled','hit wicket')"


def q(sql):
    r = urllib.request.Request(API, data=json.dumps({"sql": sql}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=90) as resp:
        d = json.load(resp)
    cols = d.get("columns") or []
    return [dict(zip(cols, row)) for row in d.get("rows", [])]


def full_name(cs):
    """Cricsheet 'RG Sharma' / 'SA Yadav' / 'Abhishek Sharma' -> our full name, only when exactly one matches."""
    if cs in KNOWN:
        return cs
    parts = cs.split()
    if len(parts) < 2:
        return None
    ini, sur = parts[0], parts[-1]
    hits = [n for n in KNOWN if n.split()[-1] == sur and n[0] == ini[0] and (len(ini) > 3 or ini.isupper())]
    return hits[0] if len(hits) == 1 else None


def _c(row, p, kind):
    won = row.get("winner") == "India"
    return dict(player=p, kind=kind, fmt="T20I", date=dt.date.fromisoformat(str(row["start_date"])[:10]),
                opp=row["opp"], venue=row.get("venue") or "", no="",
                result=("Won" if won else "Lost" if row.get("winner") else "No result"), ha="",
                src1=f"https://www.espncricinfo.com/matches/engine/match/{row['match_id']}.html", tig=True)


def candidates():
    out = []
    try:
        bat = q(f"""
with b as (select match_id, start_date, venue, innings, bowling_team opp, striker p, sum(runs_off_bat) runs,
  sum(case when wides is null or wides = 0 then 1 else 0 end) balls
  from ball_by_ball where batting_team = 'India' and gender = 'male' and team_type = 'international'
  and match_type = 'T20' and start_date >= '{SINCE}' group by all having sum(runs_off_bat) >= 75),
d as (select distinct match_id, innings, player_dismissed p from ball_by_ball where batting_team = 'India'
  and gender = 'male' and match_type = 'T20' and player_dismissed is not null and start_date >= '{SINCE}')
select b.*, (d.p is null) notout, m.winner from b left join d using (match_id, innings, p)
join match_info m using (match_id) order by runs desc limit 300""")
        for r in bat:
            p = full_name(r["p"])
            if not p or not r["balls"]:
                continue
            c = _c(r, p, "bat"); c.update(runs=int(r["runs"]), notout=bool(r["notout"]), balls=int(r["balls"]),
                                          sr=round(100 * r["runs"] / r["balls"], 1))
            out.append(c)
        bowl = q(f"""
select bb.match_id, bb.start_date, bb.venue, bb.batting_team opp, bb.bowler p,
  sum(runs_off_bat + coalesce(wides, 0) + coalesce(noballs, 0)) conc,
  sum(case when wicket_type in {WICKET_TYPES} then 1 else 0 end) wkts, m.winner
from ball_by_ball bb join match_info m using (match_id)
where bb.bowling_team = 'India' and bb.gender = 'male' and bb.team_type = 'international' and bb.match_type = 'T20'
  and bb.start_date >= '{SINCE}' group by all having wkts >= 4 order by wkts desc, conc limit 200""")
        for r in bowl:
            p = full_name(r["p"])
            if not p:
                continue
            c = _c(r, p, "bowl"); c.update(wkts=int(r["wkts"]), conc=int(r["conc"]), overs="", econ="")
            out.append(c)
    except Exception as e:
        log("tigzig failed:", type(e).__name__, str(e)[:120])
    log(f"tigzig: {len(out)} raw candidates")
    return out


def interest(c):
    won = c["result"] == "Won"
    if c["kind"] == "bat":
        if c["runs"] < 75 or (c["runs"] < 90 and c["sr"] < 170):
            return None
        return (c["runs"] - 70) + (c["sr"] - 150) / 4 + (20 if won else 0) + (8 if c["notout"] else 0)
    if c["wkts"] < 4:
        return None
    return (c["wkts"] - 3) * 30 - c["conc"] / 2 + (20 if won else 0) + 10
