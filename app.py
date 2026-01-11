import platform
import psutil
import os
import datetime
import json
import socket
from typing import Dict, List, Any
import subprocess
import sys

def check_and_install_packages():
    """Проверка и установка необходимых пакетов"""
    required_packages = ['psutil']
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            print(f"Установка {package}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
    
    # Пробуем установить cpuinfo, но не критично если не получится
    try:
        import cpuinfo
    except ImportError:
        try:
            print("Попытка установки py-cpuinfo...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "py-cpuinfo"])
        except:
            print("Не удалось установить py-cpuinfo, будет использована упрощенная информация о CPU")

# Проверяем зависимости
check_and_install_packages()

class SystemInfoCollector:
    def __init__(self):
        self.system_info = {}
        self.os_type = platform.system()
        
    def get_basic_system_info(self) -> Dict[str, Any]:
        """Базовая информация о системе"""
        info = {
            "timestamp": datetime.datetime.now().isoformat(),
            "hostname": socket.gethostname(),
            "operating_system": platform.system(),
            "os_version": platform.version(),
            "os_release": platform.release(),
            "architecture": platform.architecture()[0],
            "machine": platform.machine(),
            "processor": platform.processor(),
            "platform": platform.platform(),
            "python_version": platform.python_version(),
        }
        return info
    
    def get_cpu_info(self) -> Dict[str, Any]:
        """Информация о процессоре"""
        info = {}
        
        try:
            # Пробуем использовать cpuinfo если доступен
            import cpuinfo
            cpu_details = cpuinfo.get_cpu_info()
            info = {
                "brand": cpu_details.get('brand_raw', 'Unknown'),
                "vendor": cpu_details.get('vendor_id_raw', 'Unknown'),
                "architecture": cpu_details.get('arch', 'Unknown'),
                "bits": cpu_details.get('bits', 'Unknown'),
                "cores_physical": psutil.cpu_count(logical=False),
                "cores_logical": psutil.cpu_count(logical=True),
                "hz_advertised": cpu_details.get('hz_advertised_friendly', 'Unknown'),
                "hz_actual": cpu_details.get('hz_actual_friendly', 'Unknown'),
            }
        except ImportError:
            # Упрощенная информация если cpuinfo не установлен
            info = {
                "brand": self._get_cpu_brand_from_proc() if self.os_type == "Linux" else platform.processor(),
                "cores_physical": psutil.cpu_count(logical=False),
                "cores_logical": psutil.cpu_count(logical=True),
            }
        except Exception as e:
            print(f"Ошибка получения информации о CPU: {e}")
            info = {
                "brand": "Unknown",
                "cores_physical": psutil.cpu_count(logical=False),
                "cores_logical": psutil.cpu_count(logical=True),
            }
        
        # Текущая загрузка CPU
        try:
            cpu_percent = psutil.cpu_percent(interval=1, percpu=True)
            info["current_usage_per_core"] = cpu_percent
            info["current_usage_total"] = psutil.cpu_percent(interval=1)
        except:
            pass
        
        # Частоты CPU
        try:
            cpu_freq = psutil.cpu_freq()
            if cpu_freq:
                info["current_frequency"] = cpu_freq.current
                if cpu_freq.min:
                    info["min_frequency"] = cpu_freq.min
                if cpu_freq.max:
                    info["max_frequency"] = cpu_freq.max
        except:
            pass
        
        # Температура CPU (работает не на всех системах)
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                info["temperatures"] = {}
                for name, entries in temps.items():
                    temp_list = []
                    for entry in entries:
                        temp_data = {
                            "current": entry.current,
                            "high": entry.high if hasattr(entry, 'high') else None,
                            "critical": entry.critical if hasattr(entry, 'critical') else None
                        }
                        if hasattr(entry, 'label') and entry.label:
                            temp_data["label"] = entry.label
                        temp_list.append(temp_data)
                    info["temperatures"][name] = temp_list
        except AttributeError:
            # sensors_temperatures может быть недоступен
            pass
        
        # Загрузка CPU по времени
        try:
            cpu_times = psutil.cpu_times_percent(interval=1)
            info["cpu_times"] = {
                "user": cpu_times.user,
                "system": cpu_times.system,
                "idle": cpu_times.idle,
                "iowait": getattr(cpu_times, 'iowait', None),
            }
        except:
            pass
        
        return info
    
    def _get_cpu_brand_from_proc(self) -> str:
        """Получение информации о CPU из /proc/cpuinfo для Linux"""
        if self.os_type != "Linux":
            return platform.processor()
        
        try:
            with open('/proc/cpuinfo', 'r') as f:
                for line in f:
                    if 'model name' in line.lower():
                        return line.split(':')[1].strip()
        except:
            pass
        
        return platform.processor()
    
    def get_memory_info(self) -> Dict[str, Any]:
        """Информация о памяти"""
        try:
            virtual_mem = psutil.virtual_memory()
            swap_mem = psutil.swap_memory()
            
            info = {
                "total_ram_gb": round(virtual_mem.total / (1024**3), 2),
                "available_ram_gb": round(virtual_mem.available / (1024**3), 2),
                "used_ram_gb": round(virtual_mem.used / (1024**3), 2),
                "ram_usage_percent": virtual_mem.percent,
                "total_swap_gb": round(swap_mem.total / (1024**3), 2),
                "used_swap_gb": round(swap_mem.used / (1024**3), 2),
                "swap_usage_percent": swap_mem.percent,
            }
            
            # Дополнительная информация о памяти
            if hasattr(virtual_mem, 'active'):
                info["active_ram_gb"] = round(virtual_mem.active / (1024**3), 2)
            if hasattr(virtual_mem, 'inactive'):
                info["inactive_ram_gb"] = round(virtual_mem.inactive / (1024**3), 2)
            if hasattr(virtual_mem, 'buffers'):
                info["buffers_gb"] = round(virtual_mem.buffers / (1024**3), 2)
            if hasattr(virtual_mem, 'cached'):
                info["cached_gb"] = round(virtual_mem.cached / (1024**3), 2)
            
            return info
        except Exception as e:
            print(f"Ошибка получения информации о памяти: {e}")
            return {"error": str(e)}
    
    def get_disk_info(self) -> List[Dict[str, Any]]:
        """Информация о дисках"""
        disks = []
        
        try:
            for partition in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    disk_info = {
                        "device": partition.device,
                        "mountpoint": partition.mountpoint,
                        "filesystem": partition.fstype,
                        "total_gb": round(usage.total / (1024**3), 2),
                        "used_gb": round(usage.used / (1024**3), 2),
                        "free_gb": round(usage.free / (1024**3), 2),
                        "usage_percent": usage.percent,
                    }
                    disks.append(disk_info)
                except (PermissionError, OSError):
                    continue
            
            # Информация о дисковых операциях
            try:
                disk_io = psutil.disk_io_counters(perdisk=False)
                if disk_io:
                    disks.append({
                        "io_counters_total": {
                            "read_count": disk_io.read_count,
                            "write_count": disk_io.write_count,
                            "read_bytes": disk_io.read_bytes,
                            "write_bytes": disk_io.write_bytes,
                            "read_time": disk_io.read_time,
                            "write_time": disk_io.write_time,
                        }
                    })
            except:
                pass
            
        except Exception as e:
            print(f"Ошибка получения информации о дисках: {e}")
        
        return disks
    
    def get_gpu_info(self) -> List[Dict[str, Any]]:
        """Информация о GPU (альтернативные методы)"""
        gpus = []
        
        # Метод 1: Через nvidia-smi для Linux
        if self.os_type == "Linux":
            try:
                result = subprocess.run(
                    ['nvidia-smi', '--query-gpu=name,driver_version,memory.total,memory.used,memory.free,temperature.gpu,utilization.gpu', '--format=csv,noheader,nounits'],
                    capture_output=True, text=True, timeout=5
                )
                
                if result.returncode == 0:
                    for i, line in enumerate(result.stdout.strip().split('\n')):
                        if line:
                            parts = [p.strip() for p in line.split(',')]
                            if len(parts) >= 7:
                                gpu_info = {
                                    "id": i,
                                    "name": parts[0],
                                    "driver": parts[1],
                                    "memory_total_mb": float(parts[2]),
                                    "memory_used_mb": float(parts[3]),
                                    "memory_free_mb": float(parts[4]),
                                    "temperature_c": float(parts[5]),
                                    "load_percent": float(parts[6]),
                                }
                                gpus.append(gpu_info)
            except (subprocess.SubprocessError, FileNotFoundError):
                pass
        
        # Метод 2: Через lspci для Linux
        if self.os_type == "Linux" and not gpus:
            try:
                result = subprocess.run(
                    ['lspci', '-v'],
                    capture_output=True, text=True, timeout=5
                )
                
                if result.returncode == 0:
                    for line in result.stdout.split('\n'):
                        if 'VGA compatible controller' in line or '3D controller' in line:
                            gpu_info = {
                                "description": line.strip(),
                                "vendor": "NVIDIA" if 'NVIDIA' in line else 
                                         "AMD" if 'AMD' in line or 'ATI' in line else 
                                         "Intel" if 'Intel' in line else "Unknown"
                            }
                            gpus.append(gpu_info)
            except (subprocess.SubprocessError, FileNotFoundError):
                pass
        
        return gpus
    
    def get_network_info(self) -> Dict[str, Any]:
        """Информация о сети"""
        info = {
            "hostname": socket.gethostname(),
            "ip_address": socket.gethostbyname(socket.gethostname()),
            "network_interfaces": [],
            "connections": [],
        }
        
        try:
            # Сетевые интерфейсы
            net_io = psutil.net_io_counters(pernic=True)
            for interface, addrs in psutil.net_if_addrs().items():
                interface_info = {
                    "interface": interface,
                    "addresses": [],
                    "stats": {},
                }
                
                for addr in addrs:
                    addr_info = {
                        "family": str(addr.family),
                        "address": addr.address,
                    }
                    
                    if hasattr(addr, 'netmask') and addr.netmask:
                        addr_info["netmask"] = addr.netmask
                    if hasattr(addr, 'broadcast') and addr.broadcast:
                        addr_info["broadcast"] = addr.broadcast
                    
                    interface_info["addresses"].append(addr_info)
                
                if interface in net_io:
                    stats = net_io[interface]
                    interface_info["stats"] = {
                        "bytes_sent": stats.bytes_sent,
                        "bytes_recv": stats.bytes_recv,
                        "packets_sent": stats.packets_sent,
                        "packets_recv": stats.packets_recv,
                    }
                
                info["network_interfaces"].append(interface_info)
            
            # Активные соединения
            try:
                connections = psutil.net_connections(kind='inet')
                for conn in connections[:10]:  # Ограничим количество
                    conn_info = {}
                    if conn.laddr:
                        conn_info["local_address"] = f"{conn.laddr.ip}:{conn.laddr.port}"
                    if hasattr(conn, 'status'):
                        conn_info["status"] = conn.status
                    if conn.raddr:
                        conn_info["remote_address"] = f"{conn.raddr.ip}:{conn.raddr.port}"
                    if conn_info:
                        info["connections"].append(conn_info)
            except (psutil.AccessDenied, AttributeError):
                pass
                
        except Exception as e:
            print(f"Ошибка получения сетевой информации: {e}")
        
        return info
    
    def get_process_info(self) -> Dict[str, Any]:
        """Информация о процессах"""
        info = {
            "total_processes": len(psutil.pids()),
            "top_processes": [],
        }
        
        try:
            # Топ 10 процессов по использованию памяти
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
                try:
                    processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # Сортируем по использованию памяти и берем топ 10
            processes_sorted = sorted(
                [p for p in processes if p['memory_percent'] is not None],
                key=lambda x: x['memory_percent'],
                reverse=True
            )[:10]
            info["top_processes"] = processes_sorted
            
        except Exception as e:
            print(f"Ошибка получения информации о процессах: {e}")
        
        return info
    
    def get_sensors_info(self) -> Dict[str, Any]:
        """Информация с датчиков (температура, вентиляторы, напряжение)"""
        sensors = {}
        
        try:
            # Температура
            if hasattr(psutil, 'sensors_temperatures'):
                temps = psutil.sensors_temperatures()
                if temps:
                    sensors["temperatures"] = {}
                    for name, entries in temps.items():
                        temp_list = []
                        for i, entry in enumerate(entries):
                            temp_data = {
                                "current": entry.current,
                            }
                            if hasattr(entry, 'label') and entry.label:
                                temp_data["label"] = entry.label
                            else:
                                temp_data["label"] = f"Sensor {i}"
                            
                            if hasattr(entry, 'high') and entry.high:
                                temp_data["high"] = entry.high
                            if hasattr(entry, 'critical') and entry.critical:
                                temp_data["critical"] = entry.critical
                            
                            temp_list.append(temp_data)
                        sensors["temperatures"][name] = temp_list
            
            # Вентиляторы
            if hasattr(psutil, 'sensors_fans'):
                fans = psutil.sensors_fans()
                if fans:
                    sensors["fans"] = {}
                    for name, entries in fans.items():
                        fan_list = []
                        for i, entry in enumerate(entries):
                            fan_data = {
                                "current": entry.current,
                            }
                            if hasattr(entry, 'label') and entry.label:
                                fan_data["label"] = entry.label
                            else:
                                fan_data["label"] = f"Fan {i}"
                            fan_list.append(fan_data)
                        sensors["fans"][name] = fan_list
            
            # Батарея (для ноутбуков)
            if hasattr(psutil, 'sensors_battery'):
                try:
                    battery = psutil.sensors_battery()
                    if battery:
                        sensors["battery"] = {
                            "percent": battery.percent,
                            "power_plugged": battery.power_plugged,
                        }
                        if hasattr(battery, 'secsleft'):
                            sensors["battery"]["secsleft"] = battery.secsleft
                except:
                    pass
                    
        except Exception as e:
            print(f"Ошибка получения информации с датчиков: {e}")
        
        return sensors
    
    def get_linux_specific_info(self) -> Dict[str, Any]:
        """Специфичная информация для Linux"""
        info = {}
        
        if self.os_type == "Linux":
            try:
                # Информация о дистрибутиве
                if os.path.exists('/etc/os-release'):
                    with open('/etc/os-release', 'r') as f:
                        for line in f:
                            if '=' in line:
                                key, value = line.strip().split('=', 1)
                                info[key.lower()] = value.strip('"')
                
                # Загрузка системы
                if os.path.exists('/proc/uptime'):
                    with open('/proc/uptime', 'r') as f:
                        uptime_seconds = float(f.readline().split()[0])
                        info["uptime_seconds"] = uptime_seconds
                        info["uptime_human"] = str(datetime.timedelta(seconds=uptime_seconds))
                
                # Информация о ядре
                info["kernel_version"] = os.uname().release
                
                # Информация о загрузке
                if os.path.exists('/proc/loadavg'):
                    with open('/proc/loadavg', 'r') as f:
                        load_data = f.read().strip().split()
                        info["load_average"] = {
                            "1min": float(load_data[0]),
                            "5min": float(load_data[1]),
                            "15min": float(load_data[2]),
                        }
                
                # Информация о памяти из /proc/meminfo
                if os.path.exists('/proc/meminfo'):
                    meminfo = {}
                    with open('/proc/meminfo', 'r') as f:
                        for line in f:
                            if ':' in line:
                                key, value = line.split(':', 1)
                                meminfo[key.strip()] = value.strip()
                    info["meminfo"] = meminfo
                
                # Информация о CPU из /proc/cpuinfo
                if os.path.exists('/proc/cpuinfo'):
                    cpuinfo_list = []
                    current_cpu = {}
                    with open('/proc/cpuinfo', 'r') as f:
                        for line in f:
                            if line.strip():
                                if ':' in line:
                                    key, value = line.split(':', 1)
                                    current_cpu[key.strip()] = value.strip()
                            else:
                                if current_cpu:
                                    cpuinfo_list.append(current_cpu)
                                    current_cpu = {}
                    if current_cpu:
                        cpuinfo_list.append(current_cpu)
                    info["cpuinfo"] = cpuinfo_list
                
            except Exception as e:
                print(f"Ошибка получения Linux-специфичной информации: {e}")
        
        return info
    
    def collect_all_info(self) -> Dict[str, Any]:
        """Сбор всей информации"""
        print("Сбор информации о системе...")
        
        self.system_info["basic"] = self.get_basic_system_info()
        print("✓ Базовая информация")
        
        self.system_info["cpu"] = self.get_cpu_info()
        print("✓ Информация о процессоре")
        
        self.system_info["memory"] = self.get_memory_info()
        print("✓ Информация о памяти")
        
        self.system_info["disks"] = self.get_disk_info()
        print("✓ Информация о дисках")
        
        self.system_info["gpu"] = self.get_gpu_info()
        if self.system_info["gpu"]:
            print("✓ Информация о GPU")
        else:
            print("⚠ Информация о GPU недоступна")
        
        self.system_info["network"] = self.get_network_info()
        print("✓ Информация о сети")
        
        self.system_info["processes"] = self.get_process_info()
        print("✓ Информация о процессах")
        
        self.system_info["sensors"] = self.get_sensors_info()
        print("✓ Информация с датчиков")
        
        if self.os_type == "Linux":
            self.system_info["linux_specific"] = self.get_linux_specific_info()
            print("✓ Linux-специфичная информация")
        
        print("\n" + "="*50)
        print("Сбор информации завершен!")
        
        return self.system_info
    
    def save_to_file(self, filename: str = "system_info.json"):
        """Сохранение информации в файл"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.system_info, f, indent=2, ensure_ascii=False, default=str)
            print(f"\nИнформация сохранена в файл: {filename}")
        except Exception as e:
            print(f"Ошибка сохранения файла: {e}")
    
    def print_summary(self):
        """Вывод краткой сводки"""
        print("\n" + "="*60)
        print("КРАТКАЯ СВОДКА О СИСТЕМЕ")
        print("="*60)
        
        basic = self.system_info.get("basic", {})
        cpu = self.system_info.get("cpu", {})
        memory = self.system_info.get("memory", {})
        disks = self.system_info.get("disks", [])
        
        print(f"Система: {basic.get('operating_system', 'Unknown')} {basic.get('os_release', '')}")
        print(f"Процессор: {cpu.get('brand', 'Unknown')}")
        print(f"Ядер: {cpu.get('cores_physical', '?')} физических, {cpu.get('cores_logical', '?')} логических")
        
        if "current_usage_total" in cpu:
            print(f"Загрузка CPU: {cpu.get('current_usage_total', 0):.1f}%")
        
        # Температура CPU
        if "temperatures" in cpu:
            for sensor_name, temps in cpu["temperatures"].items():
                for temp in temps[:1]:  # Первый датчик
                    if "current" in temp:
                        print(f"Температура ({sensor_name}): {temp['current']:.1f}°C")
                        break
        
        if memory and "total_ram_gb" in memory:
            print(f"Память: {memory.get('used_ram_gb', 0):.1f} GB / {memory.get('total_ram_gb', 0):.1f} GB ({memory.get('ram_usage_percent', 0):.1f}%)")
        
        if disks:
            print("\nДиски:")
            for disk in disks[:3]:  # Показываем первые 3 диска
                if "device" in disk:
                    print(f"  {disk['device']}: {disk['used_gb']:.1f} GB / {disk['total_gb']:.1f} GB ({disk['usage_percent']:.1f}%)")
        
        # Информация о загрузке для Linux
        if self.os_type == "Linux" and "linux_specific" in self.system_info:
            linux_info = self.system_info["linux_specific"]
            if "load_average" in linux_info:
                load = linux_info["load_average"]
                print(f"\nЗагрузка системы: {load.get('1min', 0):.2f} (1мин) {load.get('5min', 0):.2f} (5мин) {load.get('15min', 0):.2f} (15мин)")
            
            if "uptime_human" in linux_info:
                print(f"Время работы: {linux_info['uptime_human']}")
        
        print("="*60)

def main():
    """Основная функция"""
    print("="*60)
    print("СБОРЩИК ПОЛНОЙ ИНФОРМАЦИИ О СИСТЕМЕ")
    print("="*60)
    
    # Создаем экземпляр сборщика
    collector = SystemInfoCollector()
    
    # Собираем всю информацию
    system_info = collector.collect_all_info()
    
    # Выводим краткую сводку
    collector.print_summary()
    
    # Сохраняем в файл
    collector.save_to_file()
    
    # Дополнительные опции
    print("\nДополнительные опции:")
    print("1. Показать детальную информацию о CPU")
    print("2. Показать информацию о памяти")
    print("3. Показать информацию о дисках")
    print("4. Показать информацию о сети")
    print("5. Показать информацию с датчиков")
    print("6. Сохранить в другой файл")
    print("7. Выйти")
    
    while True:
        try:
            choice = input("\nВыберите опцию (1-7): ").strip()
            
            if choice == "1":
                cpu_info = system_info.get("cpu", {})
                print("\n" + "="*40)
                print("ДЕТАЛЬНАЯ ИНФОРМАЦИЯ О ПРОЦЕССОРЕ")
                print("="*40)
                for key, value in cpu_info.items():
                    if key != "current_usage_per_core":
                        if isinstance(value, dict):
                            print(f"\n{key}:")
                            for k, v in value.items():
                                print(f"  {k}: {v}")
                        else:
                            print(f"{key}: {value}")
            
            elif choice == "2":
                memory_info = system_info.get("memory", {})
                print("\n" + "="*40)
                print("ИНФОРМАЦИЯ О ПАМЯТИ")
                print("="*40)
                for key, value in memory_info.items():
                    print(f"{key}: {value}")
            
            elif choice == "3":
                disks_info = system_info.get("disks", [])
                print("\n" + "="*40)
                print("ИНФОРМАЦИЯ О ДИСКАХ")
                print("="*40)
                for i, disk in enumerate(disks_info):
                    if "device" in disk:
                        print(f"\nДиск #{i+1}:")
                        for key, value in disk.items():
                            if key != "io_counters_total":
                                print(f"  {key}: {value}")
            
            elif choice == "4":
                network_info = system_info.get("network", {})
                print("\n" + "="*40)
                print("ИНФОРМАЦИЯ О СЕТИ")
                print("="*40)
                for key, value in network_info.items():
                    if key not in ["network_interfaces", "connections"]:
                        print(f"{key}: {value}")
                
                print("\nСетевые интерфейсы:")
                for iface in network_info.get("network_interfaces", [])[:3]:
                    print(f"\n  Интерфейс: {iface.get('interface')}")
                    for addr in iface.get("addresses", [])[:2]:
                        print(f"    {addr.get('family')}: {addr.get('address')}")
            
            elif choice == "5":
                sensors = system_info.get("sensors", {})
                print("\n" + "="*40)
                print("ИНФОРМАЦИЯ С ДАТЧИКОВ")
                print("="*40)
                if sensors:
                    import json
                    print(json.dumps(sensors, indent=2, ensure_ascii=False, default=str))
                else:
                    print("Датчики не обнаружены или информация недоступна")
            
            elif choice == "6":
                filename = input("Введите имя файла (по умолчанию system_info.json): ").strip()
                if not filename:
                    filename = "system_info.json"
                collector.save_to_file(filename)
            
            elif choice == "7":
                print("Выход...")
                break
            
            else:
                print("Неверный выбор. Попробуйте снова.")
        
        except KeyboardInterrupt:
            print("\n\nПрограмма прервана пользователем")
            break
        except Exception as e:
            print(f"Ошибка: {e}")

if __name__ == "__main__":
    main()