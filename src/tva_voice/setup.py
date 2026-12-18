import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'tva_voice'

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
    description='호출어·정지어 감지, 음성 인식, 음성 합성',
    license='TBD',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'keyword_node = tva_voice.keyword_node:main',
        'stt_node = tva_voice.stt_node:main',
        'tts_node = tva_voice.tts_node:main',
        ],
    },
)
