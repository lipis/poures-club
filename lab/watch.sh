#!/bin/bash
# While the test runs: how busy the web processes of the simulated iPhone are, and what one of
# them is doing when it doesn't stop. $1: where to write it.
out=$1
for turn in $(seq 1 150); do
  now=$(date +%H:%M:%S)
  ps -Ao pid,pcpu,rss,etime,comm | grep -E "WebContent|/Web$|MobileSafari$" | awk -v now=$now '{n=split($NF,p,"/"); print now, $1, $2"%", int($3/1024)"MB", $4, p[n]}' >> $out/busy.txt
  for pid in $(ps -Ao pid,pcpu,comm | grep WebContent | awk '$2 > 60 {print $1}'); do
    echo $pid >> $out/hot.txt
    # Twice in a row: it isn't just reading a page.
    if [ "$(tail -2 $out/hot.txt | sort -u | wc -l)" = 1 ] && [ "$(grep -c "^$pid$" $out/hot.txt)" -ge 2 ] && [ "$(ls $out/sample-$pid-* 2>/dev/null | wc -l)" -lt 2 ]; then
      sudo sample $pid 2 -mayDie -file $out/sample-$pid-${now//:/}.txt > /dev/null 2>&1
      sudo chmod a+r $out/sample-$pid-* 2>/dev/null
    fi
  done
  sleep 8
done
