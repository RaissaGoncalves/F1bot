#!/usr/bin/env python3

import rospy
from ackermann_msgs.msg import AckermannDriveStamped
import RPi.GPIO as gpio
import time
import numpy as np
from statistics import mode, median

global set_vel

# Variáveis Globais
dt = 0
pin26_fallingtime = 0
pin26_counter = 0
speed = 0
set_vel = 0
direction = 1
dist = 0
pin26_prevtime = 0
pin26_time = 0
pin26_duration = 0
pin19_prevtime = 0
pin19_time = 0
pin19_duration = 0
speed_ant = 0
speed_med = [0] * 10
dist_med = [0] * 10
dir = 1
dir_med = [0] * 11
pin19_ant = 0
vel = 0 

# Inicializa o nó ROS antes de usar rospy.Time
rospy.init_node("Aceleration_Drive", anonymous=True)
current_time = rospy.Time.now()
last_time = rospy.Time.now()

def callback(data):
    global set_vel
    set_vel = data.drive.speed

# Configuração dos GPIOs
gpio.setwarnings(False)
gpio.setmode(gpio.BCM)
gpio.setup(26, gpio.IN, pull_up_down=gpio.PUD_DOWN)  # GPIO - INPUT ENCODER 1
gpio.setup(19, gpio.IN, pull_up_down=gpio.PUD_DOWN)  # GPIO - INPUT ENCODER 2
gpio.setup(16, gpio.OUT)  # GPIO - OUTPUT PWM
pwm2 = gpio.PWM(16, 1000)
gpio.setup(13, gpio.OUT)  # GPIO - OUTPUT TO BACK
gpio.setup(20, gpio.OUT)  # GPIO - OUTPUT TO FORWARD
pwm2.start(0)

rospy.Subscriber('Drive', AckermannDriveStamped, callback)

def steering_wheel():
    global speed, set_vel, dt, last_time, pin19_ant, pin19_time, pin26_time, speed_ant, dist, speed_med, dist_med, dir, dir_med
    
    dt_sum = 0
    count = 0
    edT = 0  # Erro Derivativo
    eprev = 0  # Erro Anterior
    eint = 0  # Erro Integral
    u = 0  # Sinal de Controle
    
    # Constantes PID
    kp = 3  # Ganho Proporcional
    kd = 0  # Ganho Derivativo
    ki = 0.0005  # Ganho Integral
    
    pub = rospy.Publisher('AcDrive', AckermannDriveStamped, queue_size=1)
    vel_time_ant = rospy.Time.now().to_sec()
    pwr = 0
    vel_med = [0] * 10
    vel_ant = 10
    
    while not rospy.is_shutdown():
        pin19 = gpio.input(19)
        pin26 = gpio.input(26)

        if pin19_ant != pin19:
            vel_time = rospy.Time.now().to_sec()
            vel = 0.0017 / (vel_time - vel_time_ant)
            vel_time_ant = vel_time
        
        pin19_ant = pin19
        dir_med.append(dir)
        dir_med.pop(0)
        real_dir = median(dir_med)

        current_time = rospy.Time.now()
        dt = (current_time - last_time).to_sec()
        dt_sum += dt
        
        if dt_sum >= 0.05:
            count = 0
            dt_sum = 0
        
        if speed > 10:
            speed = 10

         # Inicializa a variável antes de usá-la

        if vel != vel_ant:
            vel_med.append(vel)
            vel_med.pop(0)
            real_vel = median(vel_med)
            error = set_vel - real_vel
            edT = (error - eprev) / dt
            eint += error * dt
            u = kp * error + kd * edT + ki * eint
            eprev = error
            
        vel_ant = vel
        
        pwr = abs(u)
        if pwr > 100:
            pwr = 100

        dir = -1 if u < 0 else 1
        pwm2.ChangeDutyCycle(pwr)

        if dir == -1:
            gpio.output(20, 0)
            gpio.output(13, 0)
        else:
            gpio.output(13, 0)
            gpio.output(20, 1)

        AcMsg = AckermannDriveStamped()
        AcMsg.drive.speed = real_vel
        AcMsg.drive.jerk = set_vel
        pub.publish(AcMsg)

        last_time = current_time

if __name__ == '__main__':
    try:
        steering_wheel()
    except rospy.ROSInterruptException:
        rospy.logerr("ROS Interrupt Exception! Just ignore the exception!")