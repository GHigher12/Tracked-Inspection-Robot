#!/bin/sh
# Use the Ubuntu packages even if a Conda/ROS Python environment is active.
exec /usr/bin/python3 -Es /opt/tracked-inspection-robot/launch.py "$@"
