import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'tva_vision'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='pbh3828',
    description='사람 인식 (YOLO) + 라이다 거리',
    license='TBD',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'person_detector_node = tva_vision.person_detector_node:main',
        ],
    },
)
