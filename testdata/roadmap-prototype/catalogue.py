"""The master catalogue of Physics 3.0: one line per volume.
Run: python3 tools/catalogue.py check | yaml | table | order | paths | graph | phases | coverage
Fields: code | title | level | year or grades | pages | physics prereqs | math3 prereqs
"""
import sys
SHELVES = {
 "S": "School physics", "F": "Foundations and methods", "M": "Mechanics and dynamics",
 "E": "Electromagnetism, optics and plasma", "T": "Thermal and statistical physics",
 "Q": "Quantum physics and quantum information", "R": "Relativity and gravitation",
 "C": "Condensed matter and materials", "H": "Nuclear, particle and field theory",
 "A": "Astrophysics and cosmology", "B": "Physics of life, Earth and technology",
 "X": "Frontiers",
}
DATA = """
S1|Pushes and Pulls|elementary|1,2|130||
S2|Light and Sound|elementary|1,2|130||
S3|Hot and Cold|elementary|2,3|140|S1|
S4|Magnets and Electricity|elementary|3,4|150|S1|
S5|Earth, Moon and Sky|elementary|3,4|150|S2|
S6|Measuring the World|elementary|4,5|160|S1|S6
S7|Energy and Machines|elementary|4,5|170|S3,S4,S6|
S8|Motion and Forces|middle|6,7|240|S7|S9
S9|Matter and Particles|middle|6,7|220|S3,S6|S9
S10|Sound and Light Waves|middle|7,8|240|S2,S8|
S11|Electricity and Magnetism at School|middle|7,8|240|S8|S11
S12|Energy, Resources and Climate|middle|8|220|S7,S9|S14
S13|Space and the Universe|middle|8|240|S5,S10|
S14|Motion and Newton's Laws|high|9,10|320|S8|S15
S15|Energy, Momentum and Rotation|high|10|320|S14|S19
S16|Heat and Gases|high|10|260|S12,S15|
S17|Oscillations, Circular Motion and Gravitation|high|11|300|S15|
S18|Waves and Optics|high|11|320|S10,S17|S18
S19|Electric Circuits|high|11|280|S11,S15|
S20|Electric and Magnetic Fields|high|11,12|340|S17,S19|S23
S21|Quanta, Atoms and Nuclei|high|12|320|S18,S20|S21
S22|Relativity and the Cosmos|high|12|280|S13,S21|
S23|Experiments and Data|high|9,10,11,12|260|S14|S14
S24|Olympiad Physics: Mechanics|high|11,12|380|S17|S24
S25|Olympiad Physics: Fields, Waves, Heat and Modern Physics|high|12|400|S16,S21,S24|
F1|Estimation, Scaling and Dimensional Analysis|undergraduate|1|260|S15|A1
F2|Measurement and Uncertainty|undergraduate|1|300|S23|P1
F3|Mathematical Methods for Physics I|undergraduate|1|450|S15|N1,A1
F4|Mathematical Methods for Physics II|undergraduate|2|500|F3|N2,N5
F5|Computational Physics|undergraduate|2|400|F3,M1|C1
F6|Data Analysis for Physicists|undergraduate|2|360|F2,F5|P2
F7|History of Physics to 1945|undergraduate|2|400|S22|
F8|Experimental Methods and Instrumentation|undergraduate|3|420|F6,E2|
F9|Symmetry and Geometry for Physicists|graduate||500|F4|A3,G4
F10|Asymptotics, Perturbation and Green's Functions|graduate||420|F4|N23
F11|Large-Scale Scientific Computing|graduate||450|F6|C3,C10
F12|Machine Learning for Physics|graduate||420|F6|C12
F13|Philosophy of Physics|graduate||380|F7,Q3,R2|
F14|History of Physics since 1945|graduate||420|F7,H1|
F15|Doing Research in Physics|graduate||300|F6|
F16|How People Learn Physics|graduate||350|F6|
F17|Research in Physics Education|research||350|F16,F15|
M1|Mechanics|undergraduate|1|480|S15|N1
M2|Oscillations and Waves|undergraduate|1|360|M1|A1
M3|Analytical Mechanics|undergraduate|2|460|M2,F4|N4,A2
M4|Nonlinear Dynamics and Chaos|undergraduate|3|400|M3|N4
M5|Fluid Mechanics|undergraduate|3|450|M3,F1|N2,N5
M6|Acoustics|undergraduate|4|360|M5|
M7|Continuum Mechanics and Elasticity|graduate||450|M5|
M8|Hamiltonian Dynamics and Integrable Systems|graduate||420|M4|G16
M9|Celestial Mechanics and Astrodynamics|graduate||400|M4|
M10|Nonlinear Waves and Solitons|graduate||400|M4,M5|
M11|Turbulence|research||420|M13,T4|N30
M12|Pattern Formation and Self-Organization|research||380|M10,T5|
M13|Hydrodynamic Stability and Advanced Fluid Dynamics|graduate||420|M5|N9
E1|Electricity and Magnetism|undergraduate|1|460|M1|N2
E2|Electronics|undergraduate|2|360|E1|
E3|Optics|undergraduate|2|420|M2,E1|
E4|Electrodynamics|undergraduate|3|480|E3,F4,R1|
E5|Classical Electrodynamics|graduate||550|E4|
E6|Lasers and Photonics|graduate||450|E4,Q3|
E7|Nonlinear Optics|graduate||400|E6|
E8|Plasma Physics|graduate||460|E5,T3|
E9|Accelerator and Beam Physics|graduate||400|E5|
E10|Fusion Plasma Physics|research||420|E8|
E11|Space and Astrophysical Plasmas|research||400|E8,A3|
E12|Nanophotonics and Metamaterials|research||400|E7,C2|
E13|Attosecond and Strong-Field Physics|research||380|E7,Q4,F5|
E14|Advanced Accelerators and Light Sources|research||380|E8,E9|
T1|Thermal Physics|undergraduate|2|380|M1|N2,P1
T2|Statistical Mechanics|undergraduate|3|450|T1,Q2|
T3|Kinetic Theory and Transport|graduate||400|T2,M5|
T4|Phase Transitions and the Renormalization Group|graduate||480|T2|C19
T5|Nonequilibrium Statistical Physics|graduate||450|T2|P4
T6|Complex Systems and Networks|graduate||400|T5|D3
T7|Disordered Systems and Spin Glasses|research||420|T4|P8
T8|Exactly Solvable Models|research||420|T4|P13
T9|Stochastic Thermodynamics and the Physics of Information|research||380|T5,Q5|P5
T10|Active Matter|research||380|T5,C4|
T11|Statistical Physics of Learning|research||380|T7,F12|C12
Q1|Modern Physics|undergraduate|1|380|M2,E1|
Q2|Quantum Mechanics|undergraduate|2|500|Q1|A2
Q3|Advanced Quantum Mechanics|undergraduate|3|500|Q2,F4|
Q4|Atomic and Molecular Physics|undergraduate|4|420|Q3|
Q5|Quantum Information and Computation|undergraduate|4|450|Q2|
Q6|Quantum Optics|graduate||450|Q4,E3|
Q7|Open Quantum Systems|graduate||400|Q3,Q5,T2|
Q8|Quantum Gases and Ultracold Atoms|graduate||420|Q4,T2|
Q9|Quantum Communication and Cryptography|graduate||360|Q5|
Q10|Quantum Error Correction and Fault Tolerance|research||420|Q7|
Q11|Quantum Algorithms and Complexity|research||400|Q5|D14
Q12|Quantum Metrology, Sensing and Clocks|research||400|Q6,Q7|
Q13|Quantum Computing Hardware|research||420|Q6,Q10|
Q14|Quantum Simulation|research||380|Q8,Q10|
Q15|Foundations of Quantum Mechanics|research||380|Q7|
R1|Special Relativity|undergraduate|2|300|E1|
R2|Gravitation: A First Course in General Relativity|undergraduate|4|450|R1,M3|
R3|General Relativity|graduate||550|R2,F9|G8
R4|Black Holes|research||450|R3|C40
R5|Gravitational Waves|research||450|R3|C6
R6|Quantum Fields in Curved Spacetime|research||420|R3,H2|C16
R7|Numerical Relativity|research||400|R5,F11|C10
R8|Testing Gravity|research||400|R3|
C1|Solid State Physics|undergraduate|4|480|Q3,T2|
C2|Condensed Matter Physics|graduate||550|C1|
C3|Quantum Many-Body Theory|graduate||550|C2,F10|
C4|Soft Matter Physics|graduate||450|T2|
C5|Semiconductor Physics and Devices|undergraduate|4|400|C1|
C6|Magnetism|graduate||420|C2|
C7|Superconductivity|graduate||450|C3|
C8|Mesoscopic Physics and Quantum Transport|graduate||420|C2,Q7|
C9|Computational Materials Science|graduate||420|C2,F11|
C10|Topological Phases of Matter|research||460|C3|G5
C11|Strongly Correlated Electrons|research||460|C6,C7|
C12|Two-Dimensional and Moiré Materials|research||400|C10,C7|
C13|Frustrated Magnets and Quantum Spin Liquids|research||400|C6,C10|
C14|Tensor Networks and Many-Body Numerics|research||420|C3,F11,Q5|
C15|Quantum Dynamics out of Equilibrium|research||400|C3,Q7|
C16|Glasses, Jamming and Granular Matter|research||380|C4,T7|
C17|Spintronics and Altermagnetism|research||380|C6,C8|
H1|Nuclear and Particle Physics|undergraduate|3|450|Q2,R1|
H2|Quantum Field Theory|graduate||550|Q3,E4|A9,G12
H3|Gauge Theories and Renormalization|graduate||550|H2,F9|G12,G11
H4|The Standard Model|graduate||550|H1,H3|
H5|Nuclear Physics|graduate||450|H1,Q3|
H6|Experimental Particle Physics|graduate||420|H1,F8|
H7|Effective Field Theory|research||420|H4|
H8|Neutrino Physics|research||400|H4|
H9|Flavour Physics and CP Violation|research||400|H7|
H10|QCD, Hadrons and Lattice Field Theory|research||480|H4,F11|
H11|The Higgs Boson and Collider Physics|research||420|H4,H6,E9|
H12|Beyond the Standard Model|research||450|H7|
H13|Heavy-Ion Collisions and the Quark-Gluon Plasma|research||380|H10,T3|
H14|Conformal Field Theory|research||450|H3,T4|X15
H15|Scattering Amplitudes|research||400|H3|A30
H16|Supersymmetry, Dualities and Generalized Symmetries|research||450|H3|X7,F25
H17|String Theory|research||500|H16,R3|X5
H18|Nuclear Structure and Exotic Nuclei|research||380|H5|
H19|Precision Tests of the Standard Model|research||380|H9,Q12,H5|
A1|Astronomy|undergraduate|1|400|M1|N1
A2|Stars|undergraduate|3|440|A1,T1,Q1|
A3|Galaxies and Cosmology|undergraduate|4|440|A2,R1|
A4|Observational Astronomy|graduate||400|A1,E3,F8|
A5|Radiative Processes in Astrophysics|graduate||420|A2,E4,Q3|
A6|Stellar Structure and Evolution|graduate||450|A5|
A7|Galactic Dynamics|graduate||450|A3,M3,F6|
A8|Cosmology|graduate||500|A3,R3,T2|C15
A9|Planetary Science and Exoplanets|graduate||420|A2,M5,F6|
A10|The Early Universe|research||450|A8,H4|
A11|The Cosmic Microwave Background|research||400|A8,F6|N13
A12|Large-Scale Structure and Galaxy Surveys|research||420|A8,F6|P4
A13|Dark Matter|research||420|A8,H4|
A14|Dark Energy and the Expansion of the Universe|research||380|A12|P7
A15|Galaxy Formation|research||420|A7,A8|
A16|Compact Objects and High-Energy Astrophysics|research||450|A6,R3,H1|
A17|Exoplanet Atmospheres and Habitability|research||380|A5,A9|
A18|Nuclear Astrophysics|research||380|A6,H5|
A19|The Sun and Space Weather|research||380|A6,E11|
B1|Physics of Everyday Things|undergraduate|1|300|M1|
B2|Energy and Environmental Physics|undergraduate|2|380|T1,E1|
B3|Biological Physics|undergraduate|3|420|T2|P1
B4|Geophysics|undergraduate|4|420|M5,E4|N9
B5|Medical Physics|graduate||420|H1,E3|N8
B6|Atmosphere, Ocean and Climate Physics|graduate||450|M5,B2|
B7|Chemical Physics|graduate||420|Q4,T2|
B8|Molecular and Cellular Biophysics|graduate||420|B3,C4|
B9|Nuclear Energy and Radiation|graduate||380|H1,B2|
B10|Seismology and the Deep Earth|research||380|B4,M7,F6|
B11|Climate Dynamics and Earth System Models|research||420|B6,F11|C10
B12|Physics of the Brain|research||380|B8,T6|
B13|Physics of Society and Economics|research||360|T6|P4
B14|The Physics of Computing|graduate||380|C5,Q5|P5
X1|Quantum Gravity|research||450|R6,H17|
X2|Holography|research||450|H14,H17|N14
X3|Quantum Information in Gravity and Many-Body Physics|research||420|X2,Q10,C15|N14,P9
X4|Multi-Messenger Astrophysics|research||400|R5,A16,H8|
X5|The Dark Sector across Physics|research||420|A13,H12,Q12|
X6|Machine Learning and Physics|research||380|T11,C14|C12
X7|Quantum Materials for Quantum Technology|research||380|Q13,C12|
X8|Topology across Physics|research||400|C10,E12,H16|G5
X9|Open Problems of Physics in 2026|research||400|A14,C11,H12,Q15|
"""
FILES = {"S":"S-school.md","F":"F-foundations.md","M":"M-mechanics.md","E":"E-electromagnetism.md",
 "T":"T-thermal-statistical.md","Q":"Q-quantum.md","R":"R-relativity.md","C":"C-condensed-matter.md",
 "H":"H-nuclear-particle.md","A":"A-astrophysics.md","B":"B-life-earth-technology.md","X":"X-frontiers.md"}
def anchor(v):
    import re
    h=(v["code"]+" "+v["title"]).lower()
    return re.sub(r"[^\w -]","",h).replace(" ","-")  # GitHub keeps letters such as é
def link(v): return f"[{v['code']}]({FILES[v['code'][0]]}#{anchor(v)})"
LEVELS = ["elementary","middle","high","undergraduate","graduate","research"]
def math3_levels():
    """Levels of the Math 3.0 volumes from math3-handbook/roadmap.yaml, if a checkout is found."""
    import os,re
    p=os.environ.get("MATH3_ROADMAP",os.path.expanduser("~/github/tamnd/math3-handbook/roadmap.yaml"))
    if not os.path.exists(p): return None
    out={}
    for b in re.split(r"\n  - code: ",open(p).read())[1:]:
        m=re.search(r"\n    level: (\S+)",b)
        if m: out[b.split("\n")[0].strip()]=m.group(1)
    return out
def load():
    vols = []
    for line in DATA.strip().splitlines():
        c,t,l,y,p,pre,m = line.split("|")
        v = dict(code=c,title=t,level=l,pages=int(p),
                 prereqs=[x for x in pre.split(",") if x],
                 math3=["math3:"+x for x in m.split(",") if x])
        if l in ("elementary","middle","high"): v["grades"]=[int(x) for x in y.split(",")]
        elif l=="undergraduate": v["year"]=int(y)
        vols.append(v)
    return vols
def slug(t):
    import re
    import unicodedata
    s=unicodedata.normalize("NFKD",t).encode("ascii","ignore").decode().lower().replace("'","")
    return re.sub(r"[^a-z0-9]+","-",s).strip("-")
def rank(v): return (LEVELS.index(v["level"]), v.get("year",0) if v["level"]=="undergraduate" else 0)
def check(vols):
    by={v["code"]:v for v in vols}; errs=[]
    if len(by)!=len(vols): errs.append("duplicate code")
    for v in vols:
        for p in v["prereqs"]:
            if p not in by: errs.append(f"{v['code']}: unknown {p}"); continue
            q=by[p]
            if LEVELS.index(q["level"])>LEVELS.index(v["level"]): errs.append(f"{v['code']}: {p} higher level")
            if q["level"]==v["level"]=="undergraduate" and q["year"]>v["year"]: errs.append(f"{v['code']}: {p} later year")
    # cycles and closure
    clo={}
    def closure(c,stack=()):
        if c in stack: errs.append("cycle "+"->".join(stack+(c,))); return set()
        if c in clo: return clo[c]
        s=set()
        for p in by[c]["prereqs"]:
            if p in by: s|={p}|closure(p,stack+(c,))
        clo[c]=s; return s
    for v in vols: closure(v["code"])
    for v in vols:
        for p in v["prereqs"]:
            others=[o for o in v["prereqs"] if o!=p and o in by]
            if any(p in clo[o] for o in others): errs.append(f"{v['code']}: {p} redundant")
    m3=math3_levels()
    if m3 is not None:
        for v in vols:
            for m in v["math3"]:
                k=m[6:]
                if k not in m3: errs.append(f"{v['code']}: {m} not in Math 3.0")
                elif LEVELS.index(m3[k])>LEVELS.index(v["level"]): errs.append(f"{v['code']}: {m} higher level")
    return errs, clo

PHYSH = ["Accelerators & Beams", "Atomic, Molecular & Optical", "Condensed Matter, Materials & Applied Physics",
 "Energy Science & Technology", "Fluid Dynamics", "General Physics", "Gravitation, Cosmology & Astrophysics",
 "Interdisciplinary Physics", "Networks", "Nonlinear Dynamics", "Nuclear Physics", "Particles & Fields",
 "Physics Education Research", "Physics of Living Systems", "Plasma Physics", "Polymers & Soft Matter",
 "Quantum Information, Science & Technology", "Statistical Physics & Thermodynamics"]
def order(vols):
    """Reading order: a topological order; ties go to the lower level and year, then to catalogue order."""
    by={v["code"]:v for v in vols}; idx={v["code"]:i for i,v in enumerate(vols)}
    done=[]; seen=set()
    left=sorted(vols,key=lambda v:(rank(v),idx[v["code"]]))
    while left:
        for v in left:
            if all(p in seen for p in v["prereqs"]):
                done.append(v["code"]); seen.add(v["code"]); left.remove(v); break
    return done
def dependents(vols,clo):
    d={v["code"]:0 for v in vols}
    for c,s in clo.items():
        for p in s: d[p]+=1
    return d
PATHS = [
 ("School physics, from pushes and pulls to relativity and the cosmos", ["S12","S22","S23"]),
 ("Olympiad student", ["S25"]),
 ("Curious adult with school mathematics", ["B1","A1","F7","Q1","R1"]),
 ("Physics degree: the undergraduate core", ["C1","Q4","Q5","R2","H1","F8","M4","M5","A3","E2"]),
 ("Theoretical physicist, to the graduate core", ["H4","R3","C3","T4","M8","Q7"]),
 ("Particle physicist", ["H8","H9","H10","H11","H12"]),
 ("Nuclear and accelerator physicist", ["H13","H18","A18","E9","E14"]),
 ("Condensed matter physicist", ["C10","C11","C12","C13","C14","C15","C17"]),
 ("Soft matter, statistical and complex systems", ["C16","T8","T9","T10","T11","M12","B13"]),
 ("Quantum information scientist", ["Q9","Q10","Q11","Q15","X3"]),
 ("Quantum technologist: atoms, light and hardware", ["Q12","Q13","Q14","X7"]),
 ("Optics and photonics", ["E12","E13","Q6","Q8"]),
 ("Plasma and fusion physicist", ["E10","E11","A19"]),
 ("Gravitational physicist", ["R4","R5","R6","R7","R8"]),
 ("Cosmologist", ["A10","A11","A12","A13","A14"]),
 ("Astrophysicist", ["A15","A16","A17","A18","A19","X4"]),
 ("String theory, holography and quantum gravity", ["H14","H15","H17","X1","X2"]),
 ("Fluids, turbulence and nonlinear dynamics", ["M9","M10","M13","M11","M12","M6"]),
 ("Biological physicist", ["B8","B12","T10"]),
 ("Earth and climate physicist", ["B10","B11"]),
 ("Computational and data physicist", ["F12","C9","C14","R7","X6","B11"]),
 ("Energy and technology", ["B9","B14","E10","C5"]),
 ("Physics teacher and education researcher", ["S12","S22","S23","F17"]),
]
def path(goals,vols,clo,ordr):
    need=set(goals)
    for g in goals: need|=clo[g]
    uni=all(not g.startswith("S") for g in goals)   # university paths assume the school path
    return [c for c in ordr if c in need and not (uni and c.startswith("S"))]
def shelf_physh(root):
    """Read the physh field of each YAML block in the shelf files, if they exist."""
    import glob,re,os
    out={}
    for f in sorted(glob.glob(os.path.join(root,"[A-Z]-*.md"))):
        code=None
        for line in open(f):
            m=re.match(r"code:\s*(\S+)",line)
            if m: code=m.group(1)
            if line.startswith("physh:") and code:
                out[code]=[n for n in PHYSH if n in line]
    return out
if __name__=="__main__":
    vols=load(); cmd=sys.argv[1] if len(sys.argv)>1 else "check"
    errs,clo=check(vols)
    if cmd=="check":
        print("\n".join(errs) or "ok"); print(len(vols),"volumes",sum(v["pages"] for v in vols),"pages")
        from collections import Counter
        print(Counter(v["level"] for v in vols)); print(Counter(v["code"][0] for v in vols))
        if math3_levels() is None: print("math3 codes not checked: no roadmap.yaml of math3-handbook (set MATH3_ROADMAP)")
        sys.exit(1 if errs else 0)
    elif cmd=="yaml":
        for v in vols:
            print(f"### {v['code']} {v['title']}\n\n```yaml\ncode: {v['code']}\ntitle: {v['title']}\nslug: {slug(v['title'])}\nshelf: {v['code'][0]}\nlevel: {v['level']}")
            if "year" in v: print(f"year: {v['year']}")
            if "grades" in v: print(f"grades: {v['grades']}")
            print(f"prereqs: [{', '.join(v['prereqs'])}]\nmath3: [{', '.join(v['math3'])}]\npages: {v['pages']}\nstatus: planned\n```\n")
    elif cmd=="table":
        for sh,name in SHELVES.items():
            vs=[v for v in vols if v["code"][0]==sh]
            print(f"\n### {sh}: {name} ({len(vs)} volumes, {sum(v['pages'] for v in vs)} pages)\n")
            print("| Code | Title | Level | Year or grades | Pages | Prerequisites | Math 3.0 |\n| --- | --- | --- | --- | --- | --- | --- |")
            for v in vs:
                yg=str(v.get("year","")) or ", ".join(map(str,v.get("grades",[])))
                print(f"| {v['code']} | {v['title']} | {v['level']} | {yg} | {v['pages']} | {', '.join(v['prereqs'])} | {', '.join(x[6:] for x in v['math3'])} |")

    elif cmd=="order":
        print(", ".join(order(vols)))
    elif cmd in ("paths","graph","phases","coverage"):
        by={v["code"]:v for v in vols}; ordr=order(vols); dep=dependents(vols,clo)
        pg=lambda cs: sum(by[c]["pages"] for c in cs)
        if cmd=="paths":
            print("| # | Reader | Goals | Codes | Volumes | Pages |\n| --- | --- | --- | --- | --- | --- |")
            for i,(r,g) in enumerate(PATHS):
                cs=path(g,vols,clo,ordr)
                print(f"| {i} | {r} | {', '.join(g)} | {', '.join(cs)} | {len(cs)} | {pg(cs):,} |")
        elif cmd=="graph":
            E=sum(len(v["prereqs"]) for v in vols); M=sum(len(v["math3"]) for v in vols)
            m3=sorted({x for v in vols for x in v["math3"]})
            depth={}
            for c in ordr: depth[c]=1+max([depth[p] for p in by[c]["prereqs"]],default=0)
            deep=max(ordr,key=lambda c:depth[c]); chain=[deep]
            while by[chain[-1]]["prereqs"]:
                chain.append(max(by[chain[-1]]["prereqs"],key=lambda p:depth[p]))
            sinks=[c for c in ordr if dep[c]==0]; srcs=[c for c in ordr if not by[c]["prereqs"]]
            print(f"- volumes {len(vols)}; physics edges {E}; math3 edges {M}; distinct math3 volumes {len(m3)}")
            print("- Math 3.0 volumes used:", ", ".join(x[6:] for x in m3))
            print(f"- longest chain {depth[deep]}: "+" -> ".join(reversed(chain)))
            print(f"- sources {len(srcs)}: {', '.join(srcs)}")
            print(f"- sinks {len(sinks)}: {', '.join(sinks)}\n")
            print("| Code | Title | Level | Direct prerequisites | Depth | Dependents (all) |\n| --- | --- | --- | --- | --- | --- |")
            for c in ordr:
                v=by[c]; print(f"| {c} | {v['title']} | {v['level']} | {len(v['prereqs'])} | {depth[c]} | {dep[c]} |")
        elif cmd=="phases":
            def tab(cs):
                print("| Order | Volume | Pages | Dependents | Prerequisites |\n| --- | --- | --- | --- | --- |")
                for i,c in enumerate(cs,1):
                    v=by[c]; print(f"| {i} | {c} {v['title']} | {v['pages']} | {dep[c]} | {', '.join(v['prereqs'])} |")
                print(f"\nTotal: {len(cs)} volumes, {pg(cs):,} pages.\n")
            def wave(sel):
                cs=[c for c in ordr if sel(by[c])]
                # inside a phase: topological, with more dependents first
                out=[];seen=set()
                while cs:
                    ready=[c for c in cs if all(p in seen or p not in cs for p in by[c]["prereqs"])]
                    c=max(ready,key=lambda c:(dep[c],-ordr.index(c))); out.append(c); seen.add(c); cs.remove(c)
                return out
            for name,sel in [("Phases 1 and 2: year 1",lambda v:v.get("year")==1),("Phase 4: year 2",lambda v:v.get("year")==2),
                             ("Phase 5: year 3",lambda v:v.get("year")==3),("Phase 6: year 4",lambda v:v.get("year")==4),
                             ("Phase 7: graduate",lambda v:v["level"]=="graduate"),
                             ("Phase 8: research",lambda v:v["level"]=="research"),
                             ("School track",lambda v:v["level"] in ("elementary","middle","high"))]:
                print(f"### {name}\n")
                if name=="School track":   # written high school first, then middle, elementary, olympiad
                    cs=[c for c in ordr if sel(by[c])]; oly=["S24","S25"]
                    key=lambda c:({"high":0,"middle":1,"elementary":2}[by[c]["level"]], ordr.index(c))
                    tab(sorted([c for c in cs if c not in oly],key=key)+oly)
                else: tab(wave(sel))
        elif cmd=="coverage":
            import os
            ph=shelf_physh(os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
            print("| Discipline | School | Undergraduate | Graduate | Research |\n| --- | --- | --- | --- | --- |")
            bad=[]
            for d in PHYSH:
                cs=[c for c in ordr if d in ph.get(c,[])]
                f=lambda L:", ".join(link(by[c]) for c in cs if by[c]["level"] in L) or "none"
                g,r=f(["graduate"]),f(["research"])
                if g=="none" or r=="none": bad.append(d)
                print(f"| {d} | {f(['elementary','middle','high'])} | {f(['undergraduate'])} | {g} | {r} |")
            print(f"\nThe shelf files give disciplines for {len(ph)} of {len(vols)} volumes.\n")
            print("Disciplines without a graduate or a research volume:", "; ".join(bad) or "none.")
            miss=[c for c in ordr if not ph.get(c)]
            if miss: print("\nVolumes without disciplines:", ", ".join(miss)+".")
            if bad or miss: sys.exit(1)
    elif cmd=="volumes":
        from collections import Counter
        by={v["code"]:v for v in vols}; ordr=order(vols)
        T=lambda vs: sum(v["pages"] for v in vs)
        print("# All volumes\n")
        print("This file is generated from the master catalogue by `python3 tools/regen.py` (README.md, section \"The checks\"). Do not edit it by hand. It lists every volume of Physics 3.0 by level, and inside a level by shelf and code. Each code links to the plan of the volume in its shelf file.\n")
        print("## Totals\n\n| Level | Volumes | Pages |\n| --- | --- | --- |")
        for l in LEVELS:
            vs=[v for v in vols if v["level"]==l]; print(f"| {l} | {len(vs)} | {T(vs):,} |")
        print(f"| total | {len(vols)} | {T(vols):,} |\n")
        print("| Shelf | Volumes | Pages |\n| --- | --- | --- |")
        for sh,name in SHELVES.items():
            vs=[v for v in vols if v["code"][0]==sh]; print(f"| [{sh} {name}]({FILES[sh]}) | {len(vs)} | {T(vs):,} |")
        print("\n## Shelves by level\n")
        print("| Shelf | " + " | ".join(LEVELS) + " |\n| --- |" + " --- |"*len(LEVELS))
        for sh,name in SHELVES.items():
            c=Counter(v["level"] for v in vols if v["code"][0]==sh)
            print(f"| {sh} | " + " | ".join(str(c.get(l,"")) for l in LEVELS) + " |")
        for l in LEVELS:
            vs=[v for v in vols if v["level"]==l]
            print(f"\n## {l.capitalize()}\n")
            if l in ("elementary","middle","high"):
                print("| Code | Title | Grades | Prerequisites | Math 3.0 | Pages |\n| --- | --- | --- | --- | --- | --- |")
                for v in vs:
                    g=v["grades"]; gs=f"{g[0]} to {g[-1]}" if len(g)>1 else str(g[0])
                    print(f"| {link(v)} | {v['title']} | {gs} | {', '.join(v['prereqs']) or 'none'} | {', '.join(x[6:] for x in v['math3']) or ''} | {v['pages']} |")
            elif l=="undergraduate":
                for y in (1,2,3,4):
                    ys=[v for v in vs if v["year"]==y]
                    print(f"### Year {y} ({len(ys)} volumes, {T(ys):,} pages)\n")
                    print("| Code | Title | Prerequisites | Math 3.0 | Pages |\n| --- | --- | --- | --- | --- |")
                    for v in ys:
                        print(f"| {link(v)} | {v['title']} | {', '.join(v['prereqs'])} | {', '.join(x[6:] for x in v['math3'])} | {v['pages']} |")
                    print()
            else:
                print("| Code | Title | Shelf | Prerequisites | Math 3.0 | Pages |\n| --- | --- | --- | --- | --- | --- |")
                for v in vs:
                    print(f"| {link(v)} | {v['title']} | {v['code'][0]} | {', '.join(v['prereqs'])} | {', '.join(x[6:] for x in v['math3'])} | {v['pages']} |")
        print("\n## Reading order\n\nA topological order of the graph: every volume comes after all its prerequisites, and ties go to the lower level and year, then to the order of the catalogue. The reading paths of paths.md are taken from this order.\n")
        print(", ".join(ordr))
