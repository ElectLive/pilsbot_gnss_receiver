For testing purposes, soft-link the corresponding ttyACM0 device to /dev/ttyGPS.
To find out which device it is, either look at dmesg output, or ask `gpsctl`.

For use in docker env, also change permissions.

```bash
export gps_dev=ttyACM0
sudo chmod o+rw /dev/$gps_dev
sudo ln -s /dev/$gps_dev /dev/ttyGPS
```

## Configuration

`config/u-blox.yaml` configures `nmea_navsat_driver`'s `nmea_serial_driver` for
the u-blox M8 USB receiver: `/fix` in frame `gps` (the URDF link), from GGA. The
receiver sends plain NMEA (no RTK) at 1 Hz, its default rate; localisation
assumes metre-level fixes at about 1 Hz.

The driver turns GGA's HDOP into the covariance of `/fix`: (HDOP × epe)² east
and north, where epe is the estimated position error for the fix quality.
`epe_quality1: 2.1` (m) is set for a standalone fix (quality 1), matching the
M8's 2.5 m CEP and the M8-like error the simulation adds to `/fix`; the
driver's default is 4.0 m. The other qualities keep the driver's defaults. The
receiver's own error estimate (GST) is not used: it would need receiver
configuration.
