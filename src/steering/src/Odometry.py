#!/usr/bin/env python3

from tf.transformations import euler_from_quaternion, quaternion_from_euler
import tf2_ros
import rospy
import numpy as np
import math
from ackermann_msgs.msg import AckermannDriveStamped
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point, Pose, Quaternion, Twist, Vector3
from sensor_msgs.msg import Imu

class OdometryEstimator:
    def __init__(self):
        # Initialize variables
        self.speed = 0.0
        self.orientation_list = None
        self.x = 0.0
        self.y = 0.0
        self.speedM = [0.0] * 5  # Moving average window
        self.x_speed = 0.0
        self.y_speed = 0.0
        self.roll = 0.0
        self.pitch = 0.0
        self.yaw = 0.0
        
        # ROS setup
        rospy.init_node("odometry_estimator", anonymous=True)
        
        # Publishers and Broadcasters
        self.odom_pub = rospy.Publisher("odom_acker", Odometry, queue_size=1)
        self.odom_broadcaster = tf2_ros.TransformBroadcaster()
        
        # Subscribers
        rospy.Subscriber('AcDrive', AckermannDriveStamped, self.speed_callback)
        rospy.Subscriber('/imu/data', Imu, self.imu_callback)
        
        # Time tracking
        self.last_time = rospy.Time.now()
        
    def speed_callback(self, data):
        self.speed = data.drive.speed
        
    def imu_callback(self, data):
        orientation_q = data.orientation
        self.orientation_list = [
            orientation_q.x, 
            orientation_q.y,
            orientation_q.z, 
            orientation_q.w
        ]
        (self.roll, self.pitch, self.yaw) = euler_from_quaternion(self.orientation_list)
        
    def estimate_odometry(self):
        rate = rospy.Rate(100)  # 100 Hz
        while not rospy.is_shutdown():
            current_time = rospy.Time.now()
            dt = (current_time - self.last_time).to_sec()
            
            # Update moving average of speed
            self.speedM.append(self.speed)
            if len(self.speedM) > 5:
                self.speedM.pop(0)
            sm = np.mean(self.speedM)
            
            # Deadband for very low speeds
            if abs(sm) < 0.3:
                sm = 0.0
                
            # Calculate velocities in world frame
            self.x_speed = sm * math.cos(self.yaw)
            self.y_speed = sm * math.sin(self.yaw)
            
            # Update position
            self.x += self.x_speed * dt
            self.y += self.y_speed * dt
            
            # Create quaternion from Euler angles
            odom_quat = quaternion_from_euler(self.roll, self.pitch, self.yaw)
            
            # Publish transform
            transform = tf2_ros.TransformStamped()
            transform.header.stamp = current_time
            transform.header.frame_id = "odom"
            transform.child_frame_id = "base_link"
            transform.transform.translation.x = self.x
            transform.transform.translation.y = self.y
            transform.transform.translation.z = 0.0
            transform.transform.rotation.x = odom_quat[0]
            transform.transform.rotation.y = odom_quat[1]
            transform.transform.rotation.z = odom_quat[2]
            transform.transform.rotation.w = odom_quat[3]
            self.odom_broadcaster.sendTransform(transform)
            
            # Publish odometry message
            odom = Odometry()
            odom.header.stamp = current_time
            odom.header.frame_id = "odom"
            odom.child_frame_id = "base_link"
            
            odom.pose.pose = Pose(
                Point(self.x, self.y, 0.),
                Quaternion(*odom_quat)
            )
            
            odom.twist.twist = Twist(
                Vector3(self.x_speed, self.y_speed, 0), 
                Vector3(0, 0, 0)
            )
            
            self.odom_pub.publish(odom)
            
            # Debug prints (commented out for normal operation)
            # rospy.loginfo_throttle(1.0, f"Position: x={self.x:.2f}, y={self.y:.2f}")
            # rospy.loginfo_throttle(1.0, f"Velocity: vx={self.x_speed:.2f}, vy={self.y_speed:.2f}")
            
            rate.sleep()
            self.last_time = current_time

if __name__ == '__main__':
    try:
        estimator = OdometryEstimator()
        estimator.estimate_odometry()
    except rospy.ROSInterruptException:
        rospy.logerr("ROS Interrupt Exception! Shutting down...")