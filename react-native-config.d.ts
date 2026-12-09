declare module "react-native-config" {
  export interface NativeConfig {
    RUS_API_URL?: string;
    RUS_API_TOKEN?: string;
  }

  const Config: NativeConfig;
  export default Config;
}
