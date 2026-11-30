# config/u-blox.yaml: the parameters of nmea_navsat_driver's
# nmea_serial_driver for the u-blox M8 USB receiver.
#
# The static tests read the file. The driver test runs the installed
# nmea_serial_driver with it on a pseudo terminal instead of /dev/ttyGPS,
# writes the NMEA sentences an M8 sends once a second, and checks that the
# driver starts with the file and publishes /fix and /time_reference as
# configured.
#
# What the driver test proves is limited: of the file's values only baud
# (driver default 4800) and epe_quality1 (driver default 4.0) differ from the
# driver's defaults, so only they are confirmed through the driver's
# behaviour (the rate it opens the port at, and the covariance of /fix).
# frame_id 'gps', time_ref_source 'gps' and useRMC False are the driver's
# defaults too (nmea_navsat_driver 2.0.1), so its output looks the same
# whether the file set them or not, and port is overridden on the command
# line. rclpy drops a parameter the node does not declare without a word, and
# the driver never spins, so its parameter services do not answer. Misspelt
# keys are caught by the static guard test_the_file_sets_only_checked_parameters
# (the file's keys are exactly CHECKED, names checked by hand against what
# nmea_navsat_driver 2.0.1 declares) and by the KeyError when a test indexes
# parameters(), not by the driver's behaviour.
import os
from pathlib import Path
import pty
import signal
import subprocess
import threading
import time
import tty

from ament_index_python.packages import get_package_prefix, PackageNotFoundError
import pytest
import yaml

PACKAGE = Path(__file__).resolve().parents[1]
CONFIG = PACKAGE / 'config' / 'u-blox.yaml'

# The node name nmea_navsat_driver's Ros2NMEADriver gives itself; the launch
# file does not rename it, so the file's section must carry this name.
NODE = 'nmea_navsat_driver'

# Bremen Marktplatz (53.0758 N, 8.8072 E), the default site origin.
LATITUDE = 53.0758
LONGITUDE = 8.8072

# The HDOP of the test's GGA sentences (a good M8 fix in the open).
HDOP = 1.01

# The parameter names the driver declares that the file sets. Each has a
# check in the tests; a new parameter needs one.
CHECKED = {'port', 'baud', 'frame_id', 'time_ref_source', 'useRMC', 'epe_quality1'}


def parameters():
    return yaml.safe_load(CONFIG.read_text())[NODE]['ros__parameters']


def test_the_section_is_the_drivers_node_name():
    assert list(yaml.safe_load(CONFIG.read_text())) == [NODE]


def test_the_file_sets_only_checked_parameters():
    # A static guard, not a driver check: a key outside CHECKED (a new
    # parameter, or a misspelt one the driver would drop silently) fails here.
    assert set(parameters()) == CHECKED


def test_baud_is_the_receivers_9600():
    # The M8's default UART rate. On USB CDC (/dev/ttyACM*) the rate is not
    # used, but the file says what the receiver runs at.
    assert parameters()['baud'] == 9600


def test_frame_is_the_urdf_gps_link():
    # pilsbot_description's antenna link; also the frame of /fix in old bags.
    assert parameters()['frame_id'] == 'gps'
    assert parameters().get('tf_prefix', '') == ''


def test_port_is_the_udev_link():
    assert parameters()['port'] == '/dev/ttyGPS'


def test_fix_comes_from_gga():
    # GGA carries the fix quality and HDOP, which the driver turns into a
    # covariance; RMC gives neither.
    assert parameters()['useRMC'] is False


def test_a_standalone_fix_has_the_m8s_2_1_m_per_axis():
    # GGA fix quality 1 (standalone GPS). The driver's covariance is
    # (HDOP * epe)^2 per horizontal axis; 2.1 m matches the M8's 2.5 m CEP
    # and the sim relay's [4.5, 4.5, 18] (spike decision 10,
    # pilsbot_gnss_receiver#2). The driver's default is 4.0 m.
    assert parameters()['epe_quality1'] == pytest.approx(2.1)


def test_the_one_hz_fix_rate_is_documented():
    assert '1 Hz' in CONFIG.read_text()


def nmea(body):
    checksum = 0
    for c in body:
        checksum ^= ord(c)
    return f'${body}*{checksum:02X}\r\n'.encode()


def minutes(degrees):
    whole = int(degrees)
    return whole, (degrees - whole) * 60


def m8_epoch(utc):
    """GGA and VTG for one epoch at Bremen Marktplatz, as an M8 (GN talker) sends them."""
    lat_deg, lat_min = minutes(LATITUDE)
    lon_deg, lon_min = minutes(LONGITUDE)
    gga = (f'GNGGA,{utc},{lat_deg:02d}{lat_min:08.5f},N,{lon_deg:03d}{lon_min:08.5f},E,'
           f'1,08,{HDOP:.2f},5.0,M,45.0,M,,')
    vtg = 'GNVTG,,T,,M,0.000,N,0.000,K,A'
    return nmea(gga) + nmea(vtg)


def driver():
    """Return the installed nmea_serial_driver executable, or None."""
    try:
        prefix = get_package_prefix('nmea_navsat_driver')
    except PackageNotFoundError:
        return None
    return Path(prefix) / 'lib' / 'nmea_navsat_driver' / 'nmea_serial_driver'


@pytest.fixture
def driver_on_a_pty():
    """
    Run nmea_serial_driver with the file on a pty, feeding it 1 Hz M8 epochs.

    Yields the driver's process, the pty's path and the driver's output lines.
    """
    controller, device = pty.openpty()
    tty.setraw(device)
    port = os.ttyname(device)
    process = subprocess.Popen(
        [str(driver()), '--ros-args',
         '--params-file', str(CONFIG), '-p', f'port:={port}'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        start_new_session=True)
    output = []
    stop = threading.Event()

    def read():
        for line in process.stdout:
            output.append(line)

    def feed():
        second = 0
        while not stop.is_set():
            try:
                os.write(controller, m8_epoch(f'1200{second % 60:02d}.00'))
            except OSError:
                return
            second += 1
            stop.wait(1.0)

    threads = [threading.Thread(target=read, daemon=True),
               threading.Thread(target=feed, daemon=True)]
    for thread in threads:
        thread.start()
    try:
        yield process, port, output
    finally:
        stop.set()
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        for thread in threads:
            thread.join(timeout=5)
        os.close(controller)
        os.close(device)


@pytest.mark.skipif(driver() is None, reason='nmea_navsat_driver is not installed')
def test_the_driver_runs_with_the_file(driver_on_a_pty):
    import rclpy
    from sensor_msgs.msg import NavSatFix, NavSatStatus, TimeReference

    process, port, output = driver_on_a_pty
    rclpy.init()
    node = rclpy.create_node('test_u_blox_config')
    try:
        fixes = []
        time_references = []
        node.create_subscription(NavSatFix, 'fix', fixes.append, 10)
        node.create_subscription(TimeReference, 'time_reference', time_references.append, 10)
        deadline = time.monotonic() + 30
        while not (fixes and time_references) and time.monotonic() < deadline:
            assert process.poll() is None, 'nmea_serial_driver exited:\n' + ''.join(output)
            rclpy.spin_once(node, timeout_sec=0.2)
        assert fixes, 'no /fix within 30 s'
        assert time_references, 'no /time_reference within 30 s'

        # port and baud: the driver opened the pty (the test's port override)
        # at the file's rate.
        baud = parameters()['baud']
        assert any(f'Successfully connected to {port} at {baud}.' in line
                   for line in output), ''.join(output)

        fix = fixes[0]
        assert fix.header.frame_id == parameters()['frame_id']
        assert fix.status.status == NavSatStatus.STATUS_FIX
        assert fix.latitude == pytest.approx(LATITUDE, abs=1e-6)
        assert fix.longitude == pytest.approx(LONGITUDE, abs=1e-6)
        # useRMC false: the fix comes from GGA, with a covariance from HDOP
        # (RMC's fix has none). GGA fix quality 1 selects epe_quality1:
        # (HDOP * epe)^2 east and north. Up is (2 * HDOP * 2 * epe)^2 in
        # nmea_navsat_driver 2.0.1 (its FIXME doubles the vertical std twice);
        # localisation fuses only x and y of /fix.
        epe = parameters()['epe_quality1']
        assert fix.position_covariance_type == NavSatFix.COVARIANCE_TYPE_APPROXIMATED
        assert fix.position_covariance[0] == pytest.approx((HDOP * epe) ** 2)
        assert fix.position_covariance[4] == pytest.approx((HDOP * epe) ** 2)
        assert fix.position_covariance[8] == pytest.approx((4 * HDOP * epe) ** 2)

        assert time_references[0].source == parameters()['time_ref_source']
    finally:
        node.destroy_node()
        rclpy.shutdown()
