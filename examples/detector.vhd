library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity detector is
  port(clk, rst: in std_logic;
       sample: in unsigned(11 downto 0);
       detected: out std_logic);
end entity;

architecture rtl of detector is
begin
  process(clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        detected <= '0';
      elsif sample >= 2000 then
        detected <= '1';
      else
        detected <= '0';
      end if;
    end if;
  end process;
end architecture;
