import argparse
import glob
import heapq
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from config import Config
from app.db import col
from app.monitor import get_logger

CHUNK_LINES = 250000


def _find_input_files(input_path=None):
    if input_path:
        return [input_path]
    pattern = os.path.join(Config.PROCESSED_DATA_DIR, "year=*", "month=*", "part.csv")
    files = sorted(glob.glob(pattern))
    if files:
        return files
    raw_csv = os.path.join(Config.RAW_DATA_DIR, "climate_data_20_lac.csv")
    if os.path.exists(raw_csv):
        return [raw_csv]
    raise FileNotFoundError("No partitioned CSVs in data/processed/ or raw CSV in data/raw/.")


def _stream_inputs_to_pipe(files, pipe_in):
    try:
        for path in files:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    pipe_in.write(line)
    finally:
        pipe_in.close()


def _external_sort(lines_iter, temp_dir):
    chunk_files = []
    buf = []

    def flush_buf():
        if not buf:
            return
        buf.sort(key=lambda ln: ln.split("\t", 1)[0])
        fd, tmp_path = tempfile.mkstemp(prefix="mr_sort_", suffix=".tsv", dir=temp_dir)
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.writelines(buf)
        chunk_files.append(tmp_path)
        buf.clear()

    for line in lines_iter:
        buf.append(line)
        if len(buf) >= CHUNK_LINES:
            flush_buf()
    flush_buf()
    return chunk_files


def _run_local_job(job_name, mapper_script, reducer_script, input_files, out_path):
    start = time.perf_counter()
    mr_dir = os.path.dirname(os.path.abspath(__file__))
    mapper_path = os.path.join(mr_dir, mapper_script)
    reducer_path = os.path.join(mr_dir, reducer_script)

    with tempfile.TemporaryDirectory(prefix=f"mr_{job_name}_") as tmp_dir:
        mapper_proc = subprocess.Popen(
            [sys.executable, mapper_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            text=True,
            encoding="utf-8",
            bufsize=1024 * 1024,
        )
        writer = threading.Thread(
            target=_stream_inputs_to_pipe,
            args=(input_files, mapper_proc.stdin),
            daemon=True,
        )
        writer.start()

        chunk_files = _external_sort(mapper_proc.stdout, tmp_dir)
        writer.join()
        mapper_rc = mapper_proc.wait()
        if mapper_rc != 0:
            raise RuntimeError(f"Mapper {mapper_script} failed with exit code {mapper_rc}")

        with open(out_path, "w", encoding="utf-8") as out_f:
            reducer_proc = subprocess.Popen(
                [sys.executable, reducer_path],
                stdin=subprocess.PIPE,
                stdout=out_f,
                stderr=sys.stderr,
                text=True,
                encoding="utf-8",
                bufsize=1024 * 1024,
            )
            open_chunks = [open(p, "r", encoding="utf-8") for p in chunk_files]
            try:
                merged = heapq.merge(*open_chunks, key=lambda ln: ln.split("\t", 1)[0])
                for line in merged:
                    reducer_proc.stdin.write(line)
            finally:
                reducer_proc.stdin.close()
                for f in open_chunks:
                    f.close()

            reducer_rc = reducer_proc.wait()
            if reducer_rc != 0:
                raise RuntimeError(f"Reducer {reducer_script} failed with exit code {reducer_rc}")

    duration = round(time.perf_counter() - start, 2)
    return duration


def run_local(input_path=None, log_to_db=True):
    input_files = _find_input_files(input_path)
    results_dir = os.path.join(Config.PROCESSED_DATA_DIR, "results")
    os.makedirs(results_dir, exist_ok=True)

    jobs = [
        ("avg", "avg_mapper.py", "avg_reducer.py", os.path.join(results_dir, "avg.tsv")),
        ("extreme", "extreme_mapper.py", "extreme_reducer.py", os.path.join(results_dir, "extreme.tsv")),
        ("corr", "corr_mapper.py", "corr_reducer.py", os.path.join(results_dir, "corr.tsv")),
    ]

    timings = {}
    for name, mapper, reducer, out_path in jobs:
        dur = _run_local_job(name, mapper, reducer, input_files, out_path)
        timings[name] = dur
        print(f"Job '{name}' completed in {dur}s -> {out_path}")
        if log_to_db:
            col("job_log").insert_one({
                "job": name,
                "mode": "local",
                "duration_sec": dur,
                "output_file": out_path,
                "timestamp": datetime.now(timezone.utc),
            })
        get_logger().info("MapReduce local job '%s' finished in %.2fs", name, dur)

    return timings


JOBS = [
    ("avg", "avg_mapper.py", "avg_reducer.py"),
    ("extreme", "extreme_mapper.py", "extreme_reducer.py"),
    ("corr", "corr_mapper.py", "corr_reducer.py"),
]


def _hadoop_bin():
    return os.getenv("HADOOP_BIN", "hadoop")


def _run_hadoop_job(job_name, mapper_script, reducer_script, hdfs_input, hdfs_output):
    """Run one Hadoop Streaming job. Mapper/reducer are the same
    Python scripts used by the local runner."""
    mr_dir = os.path.dirname(os.path.abspath(__file__))
    mapper_path = os.path.join(mr_dir, mapper_script)
    reducer_path = os.path.join(mr_dir, reducer_script)
    jar = Config.HADOOP_STREAMING_JAR
    if not jar:
        raise RuntimeError(
            "HADOOP_STREAMING_JAR is not set in .env. Example: "
            "/home/hduser/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.3.6.jar"
        )
    cmd = [
        _hadoop_bin(), "jar", jar,
        "-D", "mapreduce.job.name=earthscape-" + job_name,
        "-files", mapper_path + "," + reducer_path,
        "-input", hdfs_input,
        "-output", hdfs_output,
        "-mapper", "python3 " + mapper_script,
        "-reducer", "python3 " + reducer_script,
    ]
    start = time.perf_counter()
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            "Hadoop job '%s' failed (exit %d):\n%s"
            % (job_name, result.returncode, (result.stderr or result.stdout)[-2000:])
        )
    return round(time.perf_counter() - start, 2)


def run_hadoop(input_path=None, log_to_db=True, load_results=True):
    """Upload input CSV partitions to HDFS, run the three jobs on
    Hadoop Streaming, download the results and load them in MongoDB.

    Needs a running Hadoop cluster (see hadoop_start.bat for WSL2).
    """
    from storage import hdfs as hdfs_store

    hdfs_store.check_hdfs()
    input_files = _find_input_files(input_path)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    hdfs_input = hdfs_store.raw_path("input_" + stamp)
    hdfs_store.mkdir(hdfs_input)
    for local_file in input_files:
        name = os.path.basename(os.path.dirname(os.path.dirname(local_file))) + "_" + \
            os.path.basename(os.path.dirname(local_file)) + "_" + os.path.basename(local_file)
        hdfs_store.put(local_file, hdfs_input + "/" + name)
        print("Uploaded %s -> %s" % (local_file, hdfs_input))

    results_dir = os.path.join(Config.PROCESSED_DATA_DIR, "results")
    os.makedirs(results_dir, exist_ok=True)

    timings = {}
    for name, mapper, reducer in JOBS:
        hdfs_output = hdfs_store.processed_path("results_" + stamp, name)
        hdfs_store.remove(hdfs_output)
        dur = _run_hadoop_job(name, mapper, reducer, hdfs_input, hdfs_output)
        timings[name] = dur
        print("Hadoop job '%s' completed in %ss -> %s" % (name, dur, hdfs_output))

        # Hadoop writes part-00000 inside the output folder.
        local_out = os.path.join(results_dir, name + ".tsv")
        hdfs_store.get(hdfs_output + "/part-00000", local_out)
        print("Downloaded result -> %s" % local_out)

        if log_to_db:
            col("job_log").insert_one({
                "job": name,
                "mode": "hadoop",
                "duration_sec": dur,
                "output_file": hdfs_output,
                "timestamp": datetime.now(timezone.utc),
            })
        get_logger().info("MapReduce hadoop job '%s' finished in %.2fs", name, dur)

    if load_results:
        from mapreduce.load_results import load_tsv_results
        load_tsv_results(results_dir)
        print("Hadoop results loaded into MongoDB.")

    return timings


def main():
    parser = argparse.ArgumentParser(description="Run MapReduce climate jobs.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--local", action="store_true", help="Run jobs locally with Python streaming")
    mode.add_argument("--hadoop", action="store_true", help="Run jobs on Hadoop Streaming")
    parser.add_argument("--input", help="Optional single CSV input file")
    args = parser.parse_args()

    if args.local:
        run_local(args.input)
    elif args.hadoop:
        run_hadoop(args.input)


if __name__ == "__main__":
    main()
