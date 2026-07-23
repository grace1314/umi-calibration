#!/usr/bin/env python3
import statistics
import sys

import rosbag


def ms(x):
    return x * 1000.0


def summ(values):
    if not values:
        return "n=0"
    return (
        f"n={len(values)} "
        f"mean={ms(statistics.mean(values)):.3f}ms "
        f"median={ms(statistics.median(values)):.3f}ms "
        f"min={ms(min(values)):.3f}ms "
        f"max={ms(max(values)):.3f}ms"
    )


def main():
    bag_path = sys.argv[1]
    left_topics = ["/fisheye/left/image_raw/compressed", "/fisheye/left/image_raw"]
    right_topics = ["/fisheye/right/image_raw/compressed", "/fisheye/right/image_raw"]
    imu_topic = "/imu_data_raw"
    left = []
    right = []
    imu = []
    with rosbag.Bag(bag_path) as bag:
        for topic, msg, t in bag.read_messages():
            if topic in left_topics:
                left.append((msg.header.stamp.to_sec(), t.to_sec()))
            elif topic in right_topics:
                right.append((msg.header.stamp.to_sec(), t.to_sec()))
            elif topic == imu_topic:
                imu.append((msg.header.stamp.to_sec(), t.to_sec()))

    print(bag_path)
    print("left count", len(left), "right count", len(right), "imu count", len(imu))
    if left and right:
        n = min(len(left), len(right))
        print("right_header-left_header", summ([right[i][0] - left[i][0] for i in range(n)]))
        print("right_bag-left_bag", summ([right[i][1] - left[i][1] for i in range(n)]))
    if left and imu:
        print("first header left-imu", f"{ms(left[0][0] - imu[0][0]):.3f}ms")
        print("last header left-imu", f"{ms(left[-1][0] - imu[-1][0]):.3f}ms")
        print("duration header left", f"{left[-1][0] - left[0][0]:.6f}s")
        print("duration header imu", f"{imu[-1][0] - imu[0][0]:.6f}s")


if __name__ == "__main__":
    main()
