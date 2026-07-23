from setuptools import setup, find_packages

setup(
    name='umi-module',
    version='0.1.0',
    description='UMI Module',
    author='UMI Team',
    author_email='umi-dev@example.com',
    packages=find_packages(),
    python_requires='>=3.8',
    install_requires=[
        'rospy',
        'numpy',
        'opencv-python',
        'PyYAML',
    ],
)
