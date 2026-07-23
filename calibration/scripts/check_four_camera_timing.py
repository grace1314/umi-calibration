#!/usr/bin/env python3
import sys, statistics, rosbag
cams = {
    'left': ['/fisheye/left/image_raw/compressed','/fisheye/left/image_raw'],
    'right': ['/fisheye/right/image_raw/compressed','/fisheye/right/image_raw'],
    'bleft': ['/fisheye/bleft/image_raw/compressed','/fisheye/bleft/image_raw'],
    'bright': ['/fisheye/bright/image_raw/compressed','/fisheye/bright/image_raw'],
}
def ms(x): return x*1000.0
def summ(xs):
    if not xs: return 'n=0'
    return f'n={len(xs)} mean={ms(statistics.mean(xs)):.3f}ms median={ms(statistics.median(xs)):.3f}ms min={ms(min(xs)):.3f}ms max={ms(max(xs)):.3f}ms'
for bag_path in sys.argv[1:]:
    data={k:[] for k in cams}; bag_offsets={k:[] for k in cams}; imu=[]
    topic_to_cam={t:k for k,ts in cams.items() for t in ts}
    with rosbag.Bag(bag_path) as bag:
        for topic,msg,t in bag.read_messages():
            if topic in topic_to_cam:
                cam=topic_to_cam[topic]
                data[cam].append(msg.header.stamp.to_sec())
                bag_offsets[cam].append(t.to_sec()-msg.header.stamp.to_sec())
            elif topic == '/imu_data_raw':
                imu.append((msg.header.stamp.to_sec(), t.to_sec()))
    print('\nBAG', bag_path)
    for cam in ['left','right','bleft','bright']:
        print(cam, 'frames', len(data[cam]), 'bag-header', summ(bag_offsets[cam]))
    base='left'
    for cam in ['right','bleft','bright']:
        n=min(len(data[base]), len(data[cam]))
        print(f'{cam}_header-left_header', summ([data[cam][i]-data[base][i] for i in range(n)]))
    if imu:
        offs=[t-h for h,t in imu[:5000]]
        print('imu frames', len(imu), 'bag-header', summ(offs))
