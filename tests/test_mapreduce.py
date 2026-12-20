import os
import subprocess
import sys


def _run_pipe(mapper, reducer, input_text):
    mr_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "mapreduce"))
    m_res = subprocess.run(
        [sys.executable, os.path.join(mr_dir, mapper)],
        input=input_text, text=True, capture_output=True, check=True,
    )
    sorted_lines = "\n".join(sorted(m_res.stdout.splitlines(), key=lambda l: l.split("\t", 1)[0])) + "\n"
    r_res = subprocess.run(
        [sys.executable, os.path.join(mr_dir, reducer)],
        input=sorted_lines, text=True, capture_output=True, check=True,
    )
    return [ln for ln in r_res.stdout.splitlines() if ln.strip()]


SAMPLE_CSV = (
    "Record_ID,Timestamp,City,Temperature_C,Humidity_Pct,Pressure_hPa,Wind_Speed_kmh,Precipitation_mm,AQI,Condition\n"
    "1,2010-05-01 00:00:00,Lahore,20.0,40.0,1010.0,10.0,0.0,100,Clear\n"
    "2,2010-05-01 00:05:00,Lahore,46.0,60.0,1012.0,40.0,35.0,320,Rain\n"
)


def test_avg_mapreduce():
    lines = _run_pipe("avg_mapper.py", "avg_reducer.py", SAMPLE_CSV)
    assert len(lines) == 1
    parts = lines[0].split("\t")
    assert parts[0] == "Lahore,2010,05"
    assert parts[1] == "2"
    assert float(parts[2]) == 33.0  # (20 + 46) / 2
    assert float(parts[9]) == 35.0  # precip_total


def test_extreme_mapreduce():
    lines = _run_pipe("extreme_mapper.py", "extreme_reducer.py", SAMPLE_CSV)
    types = {ln.split("\t")[0] for ln in lines}
    assert types == {"Heatwave", "High Wind", "Heavy Rain", "High AQI"}


def test_corr_mapreduce():
    lines = _run_pipe("corr_mapper.py", "corr_reducer.py", SAMPLE_CSV)
    all_temp_hum = [ln for ln in lines if ln.startswith("ALL\tTemperature_C\tHumidity_Pct\t")]
    assert len(all_temp_hum) == 1
    r_val = float(all_temp_hum[0].split("\t")[3])
    assert abs(r_val - 1.0) < 1e-6
