import { Driver } from "@/features/drivers/Driver";
import { StandardDriver } from "@/features/drivers/implementations/StandardDriver";

const driver: Driver = new StandardDriver();

export const getDriver = () => driver;
