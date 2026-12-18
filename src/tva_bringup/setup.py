import os
from glob import glob
from setuptools import setup

package_name = 'tva_bringup'

setup(
    name=package_name,
    version='0.1.0',
    packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*')),
        (os.path.join('share', package_name, 'config'), glob('config/*')),
        (os.path.join('share', package_name, 'maps'), glob('maps/*')),
        (os.path.join('share', package_name, 'sounds'), glob('sounds/*')),
        (os.path.join('share', package_name, 'systemd'), glob('systemd/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='pbh3828',
    description='launch, 설정, 지도, systemd 서비스',
    license='TBD',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [],
    },
)
