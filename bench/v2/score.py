"""Score only complete, validated paired rounds with unrounded medians."""
from statistics import median, geometric_mean
import math


def score(case, count=11):
    data = case['ms']
    required = case['required']
    if (not case.get('valid') or not {'0.1','0.2'} <= set(required)
            or set(data) != set(required)
            or any(len(xs) != count or not all(math.isfinite(x) and x>0 for x in xs)
                   for xs in data.values())):
        return None
    times = {k:median(v) for k,v in data.items()}
    result = dict(old=times['0.1'],new=times['0.2'],improvement=times['0.1']/times['0.2'])
    for key,prefix in [('cpp','C++'),('rust','Rust')]:
        names = [k for k in times if k.startswith(prefix)]
        if not names:
            return None
        best = min(names,key=times.get)
        result[key]=times[best]
        result[key+'_name']=best
        result['vs_'+key]=times[best]/times['0.2']
    result['score']=min(result['vs_cpp'],result['vs_rust'])
    result['pass']=result['score']>=3
    return result


def summarize(cases,names):
    if set(cases)!=set(names) or not names:
        return None
    scores = {k:score(v) for k,v in cases.items()}
    if None in scores.values():
        return None
    ratios = {k:v['score'] for k,v in scores.items()}
    return dict(floor=min(ratios.values()),worst=min(ratios,key=ratios.get),
                passed=sum(x>=3 for x in ratios.values()),total=len(names),
                geomean=geometric_mean(ratios.values()),results=scores)
