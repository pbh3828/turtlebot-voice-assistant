import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'tva_audio'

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
    description='로봇 오디오 입출력 (EMEET OfficeCore M1A)',
    license='TBD',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'audio_capture_node = tva_audio.audio_capture_node:main',
        'audio_player_node = tva_audio.audio_player_node:main',
        ],
    },
)
