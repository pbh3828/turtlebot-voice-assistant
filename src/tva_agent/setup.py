import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'tva_agent'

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
    description='Claude 에이전트, 도구, 스케줄러, 모니터링 화면',
    license='TBD',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'agent_node = tva_agent.agent_node:main',
            'monitor_node = tva_agent.monitor_node:main',
            'where_am_i = tva_agent.where_am_i:main',
            'weather_check = tva_agent.weather_check:main',
        ],
    },
)
