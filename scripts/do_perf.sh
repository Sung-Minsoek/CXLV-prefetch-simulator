#!/bin/bash

xsbench="/home/sms224523/XSBench/openmp-threading/XSBench"
workload="${xsbench} -s large -t 20"
#workload="./stream_synthetic"

load_event="mem_inst_retired.all_loads:ppu"
store_event="mem_inst_retired.all_stores:ppu"

period=1000

sudo perf record -e ${load_event} -e ${store_event} -c ${period} -d ${workload}
sudo perf script -F event,tid,pid,addr > trace.log
