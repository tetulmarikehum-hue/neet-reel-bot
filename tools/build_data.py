"""One-time data builder: raw quiz zips  ->  data/{physics,chemistry,biology}.json

Usage:  python tools/build_data.py <quiz_data_dir> <bio11_dir> <bio12_dir>

Fixes found in the raw files:
  * quiz_data/physics_11 and physics_12 also contain CHEMISTRY chapters (duplicates of chemistry_11/12).
    Physics is therefore taken from a whitelist of real physics chapter names.
  * physics_12/12_kinetic_theory.json is a Class-11 chapter duplicate -> skipped.
  * Biology comes from the two NCERT biology packs (Class 11: 19 ch, Class 12: 13 ch).
Only reel-friendly questions are kept (short, text-only, single correct answer).
"""
import glob, json, os, re, sys, collections

QUIZ, BIO11, BIO12 = sys.argv[1:4]
OUT = os.path.join(os.path.dirname(__file__), "..", "data")

PHYS_11 = {"units_and_measurement","motion_in_a_straight_line","motion_in_a_plane","laws_of_motion",
           "work_energy_and_power","systems_of_particles_and_rotational_motion","gravitation",
           "mechanical_properties_of_solids","mechanical_properties_of_fluids",
           "thermal_properties_of_matter","thermodynamics","kinetic_theory","oscillations","waves"}
PHYS_12 = {"electric_charges_and_fields","electrostatic_potential_and_capacitance","current_electricity",
           "moving_charges_and_magnetism","magnetism_and_matter","electromagnetic_induction",
           "alternating_current","electromagnetic_waves","ray_optics_and_optical_instruments","wave_optics",
           "dual_nature_of_radiation_and_matter","atoms","nuclei",
           "semiconductor_electronics_materials_devices_and_simple_circuits"}

BAD = re.compile(r"\b(figure|fig\.|diagram|graph shown|shown below|shown in|refer to|image|picture|"
                 r"assertion|reason \(r\)|statement i|statements?:|match the|list-i|column i)\b", re.I)
MAX_Q, MAX_OPT, MAX_EXP = 190, 75, 230

def ok(q, opts, ans):
    if len(opts) != 4 or ans not in opts: return False
    if len(q) > MAX_Q or "\n" in q or BAD.search(q): return False
    if any(len(o) > MAX_OPT or "\n" in o or not o.strip() for o in opts.values()): return False
    if len(set(o.strip().lower() for o in opts.values())) < 4: return False
    return True

def clean(s): return re.sub(r"\s+", " ", (s or "")).strip()

def push(store, subj, cls, chap, cno, qid, q, opts, ans, expl, ref, diff=""):
    q = clean(q); opts = {k: clean(v) for k, v in opts.items()}
    if not ok(q, opts, ans): return
    store[subj].append({"id": qid, "class": cls, "chapter": chap, "chapter_no": cno, "q": q,
                        "o": [opts[k] for k in "ABCD"], "a": "ABCD".index(ans),
                        "e": clean(expl)[:MAX_EXP] if expl else "", "ref": ref, "d": diff})

store = collections.defaultdict(list)

# physics + chemistry (quiz_data)
for folder in ("physics_11","physics_12","chemistry_11","chemistry_12"):
    subj, cls = folder.split("_")
    subj = "physics" if subj == "physics" else "chemistry"
    for f in sorted(glob.glob(os.path.join(QUIZ, folder, "*.json"))):
        slug = re.sub(r"^\d+_", "", os.path.basename(f)[:-5])
        if subj == "physics" and slug not in (PHYS_11 if cls == "11" else PHYS_12): continue
        d = json.load(open(f, encoding="utf-8"))
        for q in d["questions"]:
            push(store, subj, cls, d["chapterName"], d["chapterNumber"], q["id"], q["question"],
                 q["options"], q["correctAnswer"], q.get("explanation"), f"NCERT Class {cls}")

# biology class 11
for f in sorted(glob.glob(os.path.join(BIO11, "chapter_*.json"))):
    d = json.load(open(f, encoding="utf-8"))
    for q in d["questions"]:
        if q.get("type") != "direct": continue
        push(store, "biology", "11", d["chapter_name"], d["chapter_number"], q["id"], q["question"],
             q["options"], q["correct_answer"], "", q.get("reference", ""))
# biology class 12
for f in sorted(glob.glob(os.path.join(BIO12, "ch*.json"))):
    if "combined" in f: continue
    d = json.load(open(f, encoding="utf-8"))
    for q in d["questions"]:
        if q.get("question_type") not in ("single_correct", "odd_one_out", "count_based"): continue
        r = q.get("reference") or {}
        ref = f"NCERT Class 12, p.{r.get('ncert_page','')}" if isinstance(r, dict) else str(r)
        push(store, "biology", "12", d["chapter_name"], d["chapter_no"], q["id"], q["question"],
             q["options"], q["correct_answer"], q.get("explanation"), ref, q.get("difficulty", ""))

os.makedirs(OUT, exist_ok=True)
for subj, items in store.items():
    seen, uniq = set(), []
    for it in items:
        key = it["q"].lower()
        if key in seen: continue
        seen.add(key); uniq.append(it)
    json.dump(uniq, open(os.path.join(OUT, f"{subj}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ch = collections.Counter((i["class"], i["chapter"]) for i in uniq)
    print(f"{subj:10s} {len(uniq):5d} reel-ready questions in {len(ch)} chapters  | with explanation: {sum(1 for i in uniq if i['e'])}")
