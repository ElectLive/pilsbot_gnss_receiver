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
